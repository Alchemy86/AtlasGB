#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/gba/core.h>
#include <mgba-util/vfs.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static struct mCore *core;
static color_t *video;
static unsigned vw, vh;

static void silent(struct mLogger *l, int cat, enum mLogLevel lv, const char *fmt, va_list args) {
	(void)l; (void)cat; (void)lv; (void)fmt; (void)args;
}
static struct mLogger quiet = { .log = silent };

int host_open(const char *rom) {
	mLogSetDefaultLogger(&quiet);
	core = mCoreFind(rom);
	if (!core) return -1;
	core->init(core);
	mCoreInitConfig(core, NULL);
	core->desiredVideoDimensions(core, &vw, &vh);
	video = calloc((size_t)vw * vh, sizeof(color_t));
	core->setVideoBuffer(core, video, vw);
	if (!mCoreLoadFile(core, rom)) return -2;
	mCoreAutoloadSave(core);
	core->reset(core);
	return 0;
}

void host_frames(int n) { while (n-- > 0) core->runFrame(core); }
void host_keys(uint32_t k) { core->setKeys(core, k); }
uint32_t host_read8(uint32_t a) { return core->busRead8(core, a); }
uint32_t host_read16(uint32_t a) { return core->busRead16(core, a); }
uint32_t host_read32(uint32_t a) { return core->busRead32(core, a); }
void host_write8(uint32_t a, uint32_t v) { core->busWrite8(core, a, v); }
void host_write16(uint32_t a, uint32_t v) { core->busWrite16(core, a, v); }
void host_write32(uint32_t a, uint32_t v) { core->busWrite32(core, a, v); }
void host_read(uint32_t a, uint8_t *out, uint32_t n) { for (uint32_t i = 0; i < n; i++) out[i] = core->busRead8(core, a + i); }
uint32_t host_frame(void) { return core->frameCounter(core); }
void host_pixels(uint8_t *out) { memcpy(out, video, (size_t)vw * vh * sizeof(color_t)); }
uint32_t host_width(void) { return vw; }
uint32_t host_height(void) { return vh; }
void host_close(void) { core->deinit(core); core = NULL; }
