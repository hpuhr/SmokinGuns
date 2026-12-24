/* Logs the time of every buffer swap of a GLX program, for tools/bench/fpsbench.py:
 *   gcc -shared -fPIC -O2 -o swaplog.so swaplog.c -ldl
 *   SWAPLOG=times.txt LD_PRELOAD=./swaplog.so ./daemon ...
 * One line per frame: seconds of CLOCK_MONOTONIC when glXSwapBuffers returned. The engine has SDL
 * linked in, which looks the function up with dlsym or glXGetProcAddress, so both are wrapped. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef void (*swap_t)(void *, unsigned long);
typedef void *(*lookup_t)(const unsigned char *);
typedef void *(*dlsym_t)(void *, const char *);

static swap_t real_swap;
static lookup_t real_lookup;
static FILE *out;

static dlsym_t real_dlsym(void) {
	static dlsym_t f;
	if (!f) f = (dlsym_t)dlvsym(RTLD_NEXT, "dlsym", "GLIBC_2.2.5");
	return f;
}

static void swap(void *display, unsigned long drawable) {
	struct timespec t;
	real_swap(display, drawable);
	if (!out) {
		const char *name = getenv("SWAPLOG");
		out = fopen(name ? name : "/dev/null", "w");
		if (!out) abort();
		setvbuf(out, NULL, _IOLBF, 0);
	}
	clock_gettime(CLOCK_MONOTONIC, &t);
	fprintf(out, "%ld.%06ld\n", (long)t.tv_sec, t.tv_nsec / 1000);
}

static void *lookup(const unsigned char *name) {
	void *f = real_lookup(name);
	if (f && !strcmp((const char *)name, "glXSwapBuffers")) { real_swap = (swap_t)f; return (void *)swap; }
	return f;
}

void *dlsym(void *handle, const char *name) {
	void *f = real_dlsym()(handle, name);
	if (f && !strcmp(name, "glXSwapBuffers")) { real_swap = (swap_t)f; return (void *)swap; }
	if (f && (!strcmp(name, "glXGetProcAddress") || !strcmp(name, "glXGetProcAddressARB"))) {
		real_lookup = (lookup_t)f;
		return (void *)lookup;
	}
	return f;
}
