#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/gba/core.h>
#include <mgba/gba/interface.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/gba/gba.h>
#include <mgba-util/vfs.h>
#include <mgba/core/blip_buf.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ROM_SIZE 0x800000u
#define EW_SIZE 0x40000u
#define IW_SIZE 0x8000u
#define MAX_ACC 65536u
#define MAX_EDGE 65536u

struct acc { uint32_t pc, addr, value, count, first; uint8_t kind, used, phase, dma; };
struct edge { uint32_t from, to, count, first; uint8_t used, phase; };

static struct mCore *core;
static struct ARMCore *cpu;
static struct GBA *gba;
static color_t *video;
static unsigned vw, vh;
static struct ARMMemory real;
static struct acc accs[MAX_ACC];
static struct edge edges[MAX_EDGE];
static uint8_t *cov_rom, *cov_ew, *cov_iw;
static uint8_t phase = 1;
static uint32_t lo1 = 0x0DF80000u, hi1 = 0x0E000000u, lo2 = 0x0E00FF80u, hi2 = 0x0E010000u;
static uint32_t lo3 = 0, hi3 = 0;
static uint32_t ticks;

static void silent(struct mLogger *l, int cat, enum mLogLevel lv, const char *fmt, va_list args) {
	(void)l; (void)cat; (void)lv; (void)fmt; (void)args;
}
static struct mLogger quiet = { .log = silent };

static uint32_t here(void) {
	return cpu->gprs[ARM_PC] - (cpu->executionMode == MODE_THUMB ? 4 : 8);
}

static uint32_t next_pc(void) {
	return cpu->gprs[ARM_PC] - (cpu->executionMode == MODE_THUMB ? 2 : 4);
}

static int watched(uint32_t a) {
	return (a >= lo1 && a < hi1) || (a >= lo2 && a < hi2) || (a >= lo3 && a < hi3);
}

static void note(uint32_t addr, uint32_t value, uint8_t kind) {
	uint32_t pc = here() | (cpu->executionMode == MODE_THUMB);
	uint8_t dma = gba->memory.activeDMA >= 0;
	uint32_t key = addr & (lo3 && addr >= lo3 && addr < hi3 && hi3 - lo3 > 0x4000 ? ~0xFFu : ~0u);
	uint32_t h = (pc * 2654435761u) ^ (key * 40503u) ^ kind ^ (dma << 8) ^ ((uint32_t)phase << 12);
	for (uint32_t i = 0; i < MAX_ACC; i++) {
		struct acc *e = &accs[(h + i) % MAX_ACC];
		if (!e->used) {
			e->used = 1; e->pc = pc; e->addr = key; e->value = value; e->kind = kind; e->count = 1;
			e->first = ticks; e->phase = phase; e->dma = dma;
			return;
		}
		if (e->pc == pc && e->addr == key && e->kind == kind && e->dma == dma && e->phase == phase) {
			e->count++; e->value = value;
			return;
		}
	}
}

static uint32_t l32(struct ARMCore *c, uint32_t a, int *cy) { uint32_t v = real.load32(c, a, cy); if (watched(a)) note(a, v, 0x34); return v; }
static uint32_t l16(struct ARMCore *c, uint32_t a, int *cy) { uint32_t v = real.load16(c, a, cy); if (watched(a)) note(a, v, 0x24); return v; }
static uint32_t l8(struct ARMCore *c, uint32_t a, int *cy) { uint32_t v = real.load8(c, a, cy); if (watched(a)) note(a, v, 0x14); return v; }
static void s32(struct ARMCore *c, uint32_t a, int32_t v, int *cy) { if (watched(a)) note(a, (uint32_t)v, 0x38); real.store32(c, a, v, cy); }
static void s16(struct ARMCore *c, uint32_t a, int16_t v, int *cy) { if (watched(a)) note(a, (uint16_t)v, 0x28); real.store16(c, a, v, cy); }
static void s8(struct ARMCore *c, uint32_t a, int8_t v, int *cy) { if (watched(a)) note(a, (uint8_t)v, 0x18); real.store8(c, a, v, cy); }

static uint32_t lm(struct ARMCore *c, uint32_t a, int m, enum LSMDirection d, int *cy) { if (watched(a)) note(a, (uint32_t)m, 0x4C); return real.loadMultiple(c, a, m, d, cy); }
static uint32_t sm(struct ARMCore *c, uint32_t a, int m, enum LSMDirection d, int *cy) { if (watched(a)) note(a, (uint32_t)m, 0x5C); return real.storeMultiple(c, a, m, d, cy); }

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
	cpu = core->cpu;
	gba = core->board;
	cov_rom = calloc(ROM_SIZE / 2, 1);
	cov_ew = calloc(EW_SIZE / 2, 1);
	cov_iw = calloc(IW_SIZE / 2, 1);
	return 0;
}

void host_hook(void) {
	real = cpu->memory;
	cpu->memory.load32 = l32; cpu->memory.load16 = l16; cpu->memory.load8 = l8;
	cpu->memory.store32 = s32; cpu->memory.store16 = s16; cpu->memory.store8 = s8;
	cpu->memory.loadMultiple = lm; cpu->memory.storeMultiple = sm;
}

void host_watch_extra(uint32_t lo, uint32_t hi) { lo3 = lo; hi3 = hi; }
void host_phase(uint32_t p) { phase = (uint8_t)p; }

int host_queue_card(const char *path) {
	FILE *f = fopen(path, "rb");
	if (!f) return -1;
	static uint8_t buf[0x10000];
	size_t n = fread(buf, 1, sizeof buf, f);
	fclose(f);
	GBACartEReaderQueueCard(gba, buf, n);
	return (int)n;
}

static void mark(uint32_t pc) {
	uint8_t *m = NULL;
	uint32_t i = 0;
	if (pc >= 0x08000000u && pc < 0x08000000u + ROM_SIZE) { m = cov_rom; i = (pc - 0x08000000u) >> 1; }
	else if (pc >= 0x02000000u && pc < 0x02000000u + EW_SIZE) { m = cov_ew; i = (pc - 0x02000000u) >> 1; }
	else if (pc >= 0x03000000u && pc < 0x03000000u + IW_SIZE) { m = cov_iw; i = (pc - 0x03000000u) >> 1; }
	if (m && !m[i]) m[i] = phase;
}

static void edge(uint32_t from, uint32_t to) {
	uint32_t h = (from * 2654435761u) ^ (to * 40503u) ^ ((uint32_t)phase << 12);
	for (uint32_t i = 0; i < MAX_EDGE; i++) {
		struct edge *e = &edges[(h + i) % MAX_EDGE];
		if (!e->used) { e->used = 1; e->from = from; e->to = to; e->count = 1; e->first = ticks; e->phase = phase; return; }
		if (e->from == from && e->to == to && e->phase == phase) { e->count++; return; }
	}
}

static int is_call(uint32_t pc, int thumb) {
	if (thumb) {
		uint16_t op = core->busRead16(core, pc);
		return (op & 0xF800) == 0xF800 || (op & 0xFF87) == 0x4780 || (op & 0xFF87) == 0x4700;
	}
	uint32_t op = core->busRead32(core, pc);
	return (op & 0x0F000000) == 0x0B000000 || (op & 0x0FFFFFF0) == 0x012FFF30 || (op & 0x0FFFFFF0) == 0x012FFF10;
}

void host_steps(uint32_t n) {
	uint32_t prev = 0, prevthumb = 0;
	while (n-- > 0) {
		uint32_t pc = next_pc();
		int thumb = cpu->executionMode == MODE_THUMB;
		mark(pc);
		if (prev && pc != prev + (prevthumb ? 2 : 4) && is_call(prev, prevthumb)) edge(prev | prevthumb, pc | thumb);
		prev = pc; prevthumb = thumb;
		core->step(core);
		ticks++;
	}
}

uint32_t host_pc(void) { return next_pc() | (cpu->executionMode == MODE_THUMB); }
uint32_t host_reg(int r) { return cpu->gprs[r]; }
void host_frames(int n) { while (n-- > 0) core->runFrame(core); }
void host_keys(uint32_t k) { core->setKeys(core, k); }
uint32_t host_read8(uint32_t a) { return core->busRead8(core, a); }
uint32_t host_read16(uint32_t a) { return core->busRead16(core, a); }
uint32_t host_read32(uint32_t a) { return core->busRead32(core, a); }
void host_read(uint32_t a, uint8_t *out, uint32_t n) { for (uint32_t i = 0; i < n; i++) out[i] = core->busRead8(core, a + i); }
uint32_t host_frame(void) { return core->frameCounter(core); }
void host_pixels(uint8_t *out) { memcpy(out, video, (size_t)vw * vh * sizeof(color_t)); }

int host_dump(const char *path) {
	FILE *f = fopen(path, "w");
	if (!f) return -1;
	for (uint32_t i = 0; i < MAX_ACC; i++) {
		struct acc *e = &accs[i];
		if (e->used) fprintf(f, "acc %08X %08X %02X %u %u %u %u %08X\n", e->pc, e->addr, e->kind, e->phase, e->dma, e->count, e->first, e->value);
	}
	for (uint32_t i = 0; i < MAX_EDGE; i++) {
		struct edge *e = &edges[i];
		if (e->used) fprintf(f, "edge %08X %08X %u %u %u\n", e->from, e->to, e->phase, e->count, e->first);
	}
	struct { uint8_t *m; uint32_t base, size; } maps[] = { { cov_rom, 0x08000000u, ROM_SIZE }, { cov_ew, 0x02000000u, EW_SIZE }, { cov_iw, 0x03000000u, IW_SIZE } };
	for (int k = 0; k < 3; k++) {
		uint32_t start = 0;
		uint8_t cur = 0;
		for (uint32_t i = 0; i <= maps[k].size / 2; i++) {
			uint8_t v = i < maps[k].size / 2 ? maps[k].m[i] : 0;
			if (v != cur) {
				if (cur) fprintf(f, "cov %08X %08X %u\n", maps[k].base + start * 2, maps[k].base + i * 2, cur);
				start = i; cur = v;
			}
		}
	}
	fclose(f);
	return 0;
}

void host_close(void) { core->deinit(core); core = NULL; }

int host_hooked(void) { return (cpu->memory.load8 == l8) | ((cpu->memory.store8 == s8) << 1) | ((cpu->memory.load32 == l32) << 2); }
void host_write16(uint32_t a, uint32_t v) { core->busWrite16(core, a, (uint16_t)v); }
void host_write32(uint32_t a, uint32_t v) { core->busWrite32(core, a, v); }
void host_write8(uint32_t a, uint32_t v) { core->busWrite8(core, a, (uint8_t)v); }

void host_audio_init(uint32_t rate) {
	core->setAudioBufferSize(core, 4096);
	double clock = core->frequency(core);
	blip_set_rates(core->getAudioChannel(core, 0), clock, rate);
	blip_set_rates(core->getAudioChannel(core, 1), clock, rate);
}

int host_audio_read(int16_t *out, int max) {
	struct blip_t *l = core->getAudioChannel(core, 0);
	struct blip_t *r = core->getAudioChannel(core, 1);
	int n = blip_samples_avail(l);
	if (n > max) n = max;
	blip_read_samples(l, out, n, 1);
	blip_read_samples(r, out + 1, n, 1);
	return n;
}

int host_run_until(uint32_t pc, uint32_t max) {
	while (max-- > 0) {
		if ((next_pc() & ~1u) == (pc & ~1u)) return 1;
		core->step(core);
	}
	return 0;
}
