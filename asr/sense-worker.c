/* Chollima: private stdin/stdout speech recognition worker. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "sherpa-onnx/c-api/c-api.h"

static int reply(FILE *out, const char *s) {
    size_t n = strlen(s);
    if (n > 1048576) return 0;
    uint32_t len = (uint32_t)n;
    return fwrite(&len, sizeof(len), 1, out) == 1 &&
        fwrite(s, 1, n, out) == n && fflush(out) == 0;
}

int main(int argc, char **argv) {
    if (argc != 5) {
        fprintf(stderr, "usage: sense-worker MODEL TOKENS LANGUAGE THREADS\n");
        return 2;
    }
    /* Keep library diagnostic messages out of the binary protocol. */
    int fd = dup(STDOUT_FILENO);
    if (fd < 0) return 2;
    FILE *out = fdopen(fd, "wb");
    if (!out || dup2(STDERR_FILENO, STDOUT_FILENO) < 0) return 2;
    SherpaOnnxOfflineRecognizerConfig cfg = {0};
    cfg.decoding_method = "greedy_search";
    cfg.model_config.num_threads = atoi(argv[4]);
    cfg.model_config.provider = "cpu";
    cfg.model_config.tokens = argv[2];
    cfg.model_config.sense_voice.model = argv[1];
    cfg.model_config.sense_voice.language = argv[3];
    cfg.model_config.sense_voice.use_itn = 1;
    const SherpaOnnxOfflineRecognizer *rec = SherpaOnnxCreateOfflineRecognizer(&cfg);
    if (!rec) return 3;
    int16_t *pcm = malloc(480000 * sizeof(*pcm));
    float *samples = malloc(480000 * sizeof(*samples));
    int rc = 0;
    if (!pcm || !samples || !reply(out, "READY")) { rc = 4; goto done; }
    for (;;) {
        uint32_t n = 0;
        size_t got = fread(&n, 1, sizeof(n), stdin);
        if (got == 0 && feof(stdin)) break;
        if (got != sizeof(n) || n > 480000) { rc = 5; break; }
        if (n == 0) break;
        if (fread(pcm, sizeof(*pcm), n, stdin) != n) { rc = 5; break; }
        for (uint32_t i = 0; i < n; ++i) samples[i] = pcm[i] / 32768.0f;
        const SherpaOnnxOfflineStream *s = SherpaOnnxCreateOfflineStream(rec);
        if (!s) { rc = 6; break; }
        SherpaOnnxAcceptWaveformOffline(s, 16000, samples, (int32_t)n);
        SherpaOnnxDecodeOfflineStream(rec, s);
        const SherpaOnnxOfflineRecognizerResult *r = SherpaOnnxGetOfflineStreamResult(s);
        int ok = r && r->text && reply(out, r->text);
        if (r) SherpaOnnxDestroyOfflineRecognizerResult(r);
        SherpaOnnxDestroyOfflineStream(s);
        if (!ok) { rc = 6; break; }
    }
done:
    free(samples);
    free(pcm);
    SherpaOnnxDestroyOfflineRecognizer(rec);
    fclose(out);
    return rc;
}
