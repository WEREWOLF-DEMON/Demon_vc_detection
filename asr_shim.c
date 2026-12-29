/* TinyASR ke C API ke upar chhota wrapper, taaki Python aasani se use kare. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "tinyasr.h"
#include "tinylid.h"

void *shim_load(const char *model, const char *vad, int threads, char *err, size_t errlen) {
    tinyasr_models *m = tinyasr_load_file(model, vad, err, errlen);
    if (m) tinyasr_set_threads(m, (uint32_t)threads);
    return m;
}

void shim_free(void *m) { tinyasr_free((tinyasr_models *)m); }

/* pack ki bhashayein: "en,ru,uk" */
void shim_langs(void *m, char *out, size_t n) {
    tinyasr_models *mm = (tinyasr_models *)m;
    size_t used = 0;
    out[0] = 0;
    for (uint32_t i = 0; i < tinyasr_lang_count(mm) && used < n; i++)
        used += snprintf(out + used, n - used, "%s%s", i ? "," : "", tinyasr_lang(mm, i));
}

static void drain(tinyasr_file *f, char *out, size_t n, size_t *used) {
    const char *js;
    while ((js = tinyasr_file_next(f)) != NULL) {
        size_t len = strlen(js);
        if (*used + len + 2 > n) continue;
        memcpy(out + *used, js, len);
        *used += len;
        out[(*used)++] = '\x1e';
        out[*used] = 0;
    }
}

int shim_run(void *m, const char *lang, const float *pcm, size_t samples,
             char *out, size_t n, char *err, size_t errlen) {
    tinyasr_file *f = tinyasr_file_new((tinyasr_models *)m, lang, 0, err, errlen);
    size_t used = 0;
    if (!f) return 0;
    out[0] = 0;
    for (size_t off = 0; off < samples; off += 16000) {
        tinyasr_file_push(f, pcm + off, samples - off < 16000 ? samples - off : 16000);
        drain(f, out, n, &used);
    }
    tinyasr_file_finish(f);
    drain(f, out, n, &used);
    tinyasr_file_free(f);
    return 1;
}

void *shim_lid_load(const uint8_t *model, size_t len, const uint8_t *vad, size_t vad_len) {
    TinylidModel *lid = tinylid_load(model, len);
    if (lid) tinylid_set_vad(lid, vad, vad_len);
    return lid;
}

int shim_lid_detect(void *lid, const float *pcm, size_t samples,
                    const char *cands, char *out, size_t n) {
    float p = 0;
    return tinylid_detect((TinylidModel *)lid, pcm, samples, cands, out, n, &p) == 1;
}
