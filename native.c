/* Host-only adapter. No music content: decode user-selected PT3 files or
 * render user-supplied register dumps through the upstream AY emulator. */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "vendor/ayumi/ayumi.h"
#include "vendor/pt3player/pt3player.h"

#define MAX_TICKS 90000
#define RATE 44100
#define SAMPLES (RATE/50)

static int put_u32(FILE *f, uint32_t n) {
    for (int i=0;i<4;i++) if (fputc((int)(n >> (8*i)) & 255, f)==EOF) return 0;
    return 1;
}
static int put_u16(FILE *f, uint16_t n) {
    return fputc(n&255,f)!=EOF && fputc(n>>8,f)!=EOF;
}
static unsigned char *read_file(const char *p, long *size, long limit) {
    FILE *f=fopen(p,"rb");
    if (!f) return NULL;
    if (fseek(f,0,SEEK_END) || (*size=ftell(f))<=0 || *size>limit || fseek(f,0,SEEK_SET)) { fclose(f); return NULL; }
    unsigned char *data=calloc((size_t)*size+1, 1);
    if (!data || fread(data,1,(size_t)*size,f)!=(size_t)*size) { free(data); fclose(f); return NULL; }
    fclose(f);
    return data;
}
static int chip_init(struct ayumi *ay) {
    if (!ayumi_configure(ay,0,1789773.0,RATE)) return 0;
    for (int ch=0;ch<3;ch++) ayumi_set_pan(ay,ch,0.5,0);
    return 1;
}

/* The offline renderer and interactive stream share the same chip state
 * update and sample conversion. One register frame = exactly 20 ms PCM. */
static int render_tick(struct ayumi *ay, const unsigned char *r, FILE *f) {
    for (int ch=0;ch<3;ch++) {
        ayumi_set_tone(ay,ch,r[2*ch] | ((r[2*ch+1]&15)<<8));
        ayumi_set_mixer(ay,ch,(r[7]>>ch)&1,(r[7]>>(ch+3))&1,(r[8+ch]>>4)&1);
        ayumi_set_volume(ay,ch,r[8+ch]&15);
    }
    ayumi_set_noise(ay,r[6]&31);
    ayumi_set_envelope(ay,r[11] | (r[12]<<8));
    if (r[13]!=255) ayumi_set_envelope_shape(ay,r[13]&15);
    unsigned char pcm[SAMPLES*2];
    for (int i=0;i<SAMPLES;i++) {
        ayumi_process(ay); ayumi_remove_dc(ay);
        double value=(ay->left+ay->right)*10000.0;
        if (value>32767) value=32767; else if (value< -32768) value=-32768;
        uint16_t sample=(uint16_t)(int16_t)value;
        pcm[i*2]=(unsigned char)sample;
        pcm[i*2+1]=(unsigned char)(sample>>8);
    }
    return fwrite(pcm,1,sizeof(pcm),f)==sizeof(pcm);
}

static int stream(void) {
#ifdef _WIN32
    if (_setmode(_fileno(stdin),_O_BINARY)<0 ||
        _setmode(_fileno(stdout),_O_BINARY)<0) return 1;
#endif
    struct ayumi ay;
    unsigned char regs[14];
    if (!chip_init(&ay)) return 1;
    size_t n;
    while ((n=fread(regs,1,sizeof(regs),stdin))==sizeof(regs)) {
        if (!render_tick(&ay,regs,stdout) || fflush(stdout)) return 1;
    }
    return (n!=0 || ferror(stdin)) ? 1 : 0;
}

static int render(const char *src, const char *dst) {
    long size;
    unsigned char *data=read_file(src,&size,MAX_TICKS*14);
    if (!data || size%14) { free(data); return 1; }
    FILE *f=fopen(dst,"wb");
    if (!f) { free(data); return 1; }
    struct ayumi ay;
    if (!chip_init(&ay)) { fclose(f); free(data); return 1; }
    uint32_t bytes=(uint32_t)(size/14)*SAMPLES*2;
    fwrite("RIFF",1,4,f); put_u32(f,bytes+36); fwrite("WAVEfmt ",1,8,f);
    put_u32(f,16); put_u16(f,1); put_u16(f,1); put_u32(f,RATE);
    put_u32(f,RATE*2); put_u16(f,2); put_u16(f,16);
    fwrite("data",1,4,f); put_u32(f,bytes);
    for (long off=0;off<size;off+=14) {
        if (!render_tick(&ay,data+off,f)) { fclose(f); free(data); return 1; }
    }
    int error=fclose(f); free(data); return error!=0;
}
static int decode(const char *src, const char *dst) {
    long size;
    unsigned char *data=read_file(src,&size,65536);
    /* Restrict to a normal three-channel PT3. TurboSound is not MSX1 PSG. */
    if (!data || size<203 || (data[98]!=0x20 && data[98]!=0) || !data[101] ||
        data[102]>=data[101] || data[100]==0 ||
        201+data[101]>=size ||
        (size>=4 && (!memcmp(data+size-4,"02TS",4)||!memcmp(data+size-4,"03TS",4)))) {
        free(data); return 1;
    }
    data[98]=0x20; /* Some older modules zero-pad the title field. */
    if (func_setup_music(data,(int)size,0,0)!=1) { free(data); return 1; }
    free(data);
    FILE *f=fopen(dst,"wb");
    if (!f) return 1;
    int previous=0;
    for (int t=0;t<MAX_TICKS;t++) {
        unsigned char r[14];
        func_play_tick(0);
        int wraps=studio_wrap_count();
        if (wraps!=previous) {
            printf("WRAP %d\n",t); previous=wraps;
            if (wraps==3) { fclose(f); return 0; }
        }
        func_getregs(r,0);
        if (fwrite(r,1,14,f)!=14) { fclose(f); return 1; }
    }
    fclose(f);
    fprintf(stderr,"PT3 loop not reached within limit\n");
    return 1;
}
int main(int argc,char **argv) {
    if (argc==2 && !strcmp(argv[1],"stream")) return stream();
    if (argc!=4) { fprintf(stderr,"usage: psg_native stream | render|pt3 SOURCE DEST\n"); return 2; }
    if (!strcmp(argv[1],"render")) return render(argv[2],argv[3]);
    if (!strcmp(argv[1],"pt3")) return decode(argv[2],argv[3]);
    return 2;
}
