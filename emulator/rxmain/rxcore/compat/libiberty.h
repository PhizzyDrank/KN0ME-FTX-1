#include <stdlib.h>
#include <string.h>
#define xmalloc malloc
#define xcalloc calloc
#define ARRAY_SIZE(a) (sizeof (a) / sizeof ((a)[0]))
