#include "dmr_rx.h"
#include <stddef.h>
void *memset(void*d,int c,size_t n){char*p=d;while(n--)*p++=c;return d;} void *memcpy(void*d,const void*s,size_t n){char*p=d;const char*q=s;while(n--)*p++=*q++;return d;}
int memcmp(const void*a,const void*b,size_t n){const unsigned char*p=a,*q=b;for(;n--;p++,q++)if(*p!=*q)return*p-*q;return 0;}
void nosink(void*c,const dmr_event*e){(void)c;(void)e;}
