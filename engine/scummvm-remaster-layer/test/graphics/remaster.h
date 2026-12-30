#include <cxxtest/TestSuite.h>

#include "common/config-manager.h"
#include "common/fs.h"

#include "engines/remaster/compositor.h"
#include "image/png.h"
#include "engines/remaster/keys.h"

#include "../system/null_osystem.h"

// Remaster Layer: keys must match the pipeline tools (Python zlib.crc32),
// the compositor must reproduce the original frame and map the mouse back,
// localized backgrounds must win over the plain ones.
class RemasterTestSuite : public CxxTest::TestSuite {
	static const Graphics::PixelFormat argb() { return Graphics::PixelFormat(4, 8, 8, 8, 8, 16, 8, 0, 24); }

	static uint32 px(const Graphics::Surface &s, int x, int y) { return *(const uint32 *)s.getBasePtr(x, y); }

	static void touch(const Common::FSNode &dir, const char *name) {
		delete dir.getChild(name).createWriteStream(false);
	}

	void makePalette(byte *pal) {
		for (int i = 0; i < 256; i++) {
			pal[i * 3] = (byte)i;
			pal[i * 3 + 1] = (byte)(255 - i);
			pal[i * 3 + 2] = (byte)(i / 2);
		}
	}

public:
	void test_keys() {
		byte frame[13 * 5];
		for (int i = 0; i < 13 * 5; i++)
			frame[i] = (byte)((i * 7) % 256);
		TS_ASSERT_EQUALS(Remaster::keyToString(Remaster::frameKey(frame, 13, 5)), Common::String("530a0dc6"));
		TS_ASSERT_EQUALS(Remaster::keyToString(Remaster::textKey("Ciao,\\mondo! E' tardi\n")), Common::String("dd24cc89"));
	}

	void test_compose_and_classic() {
		Remaster::AssetPack pack;	// not opened: no HD assets, upscaling only
		Remaster::Compositor comp(pack, 3, 4, 2, argb());
		byte pal[768];
		makePalette(pal);
		comp.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(4, 2, Graphics::PixelFormat::createFormatCLUT8());
		byte *p = (byte *)bb.getPixels();
		for (int i = 0; i < 8; i++)
			p[i] = (byte)(10 + i);
		comp.beginScene(4, 2);
		const Graphics::Surface &out = comp.compose(bb, 0, 0);
		TS_ASSERT_EQUALS(out.w, 12);
		TS_ASSERT_EQUALS(out.h, 6);
		Graphics::PixelFormat f = argb();
		// a uniform 3x3 block where the neighbours don't form a diagonal edge
		TS_ASSERT_EQUALS(px(out, 4, 1), f.RGBToColor(11, 244, 5));
		comp.setClassic(true);
		const Graphics::Surface &cl = comp.compose(bb, 0, 0);
		for (int y = 0; y < 6; y++)
			for (int x = 0; x < 12; x++) {
				byte i = p[(y / 3) * 4 + x / 3];
				TS_ASSERT_EQUALS(px(cl, x, y), f.RGBToColor(pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2]));
			}
		bb.free();
	}

	void test_widescreen_bands_and_mouse() {
		Remaster::AssetPack pack;
		Remaster::Compositor comp(pack, 3, 4, 2, argb());
		comp.setMaxExtension(1, 1);
		byte pal[768];
		makePalette(pal);
		comp.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(4, 2, Graphics::PixelFormat::createFormatCLUT8());
		memset(bb.getPixels(), 200, 8);
		comp.beginScene(4, 2);
		const Graphics::Surface &out = comp.compose(bb, 0, 0);
		TS_ASSERT_EQUALS(out.w, 18);
		Graphics::PixelFormat f = argb();
		TS_ASSERT_EQUALS(px(out, 0, 0), f.RGBToColor(0, 0, 0));		// side band (no wide picture)
		TS_ASSERT_EQUALS(px(out, 17, 5), f.RGBToColor(0, 0, 0));
		TS_ASSERT_EQUALS(px(out, 3, 0), f.RGBToColor(200, 55, 100));	// first game column
		// output pixel 10 is game column (10 / 3) - 1 = 2
		Common::Point g = comp.toGame(Common::Point(10, 4), 0);
		TS_ASSERT_EQUALS(g.x, 2);
		TS_ASSERT_EQUALS(g.y, 1);
		// clicks in the bands are clamped to the game area
		TS_ASSERT_EQUALS(comp.toGame(Common::Point(0, 0), 0).x, 0);
		TS_ASSERT_EQUALS(comp.toGame(Common::Point(17, 0), 0).x, 3);
		bb.free();
	}

	void test_localized_backgrounds() {
#if NULL_OSYSTEM_IS_AVAILABLE
		Common::install_null_g_system();
		// pack in the build tree (test/remaster.tmp/remaster/gfx/bg), empty files are enough
		Common::FSNode game(Common::Path("test/remaster.tmp"));
		Common::FSNode dir = game;
		const char *const sub[] = { "remaster", "gfx", "bg" };
		for (uint i = 0; i <= ARRAYSIZE(sub); i++) {
			if (!dir.exists())
				dir.createDirectory();
			if (i < ARRAYSIZE(sub))
				dir = dir.getChild(sub[i]);
		}
		const char *const files[] = {
			"part1_room.png", "part1_room.it.png", "part1_room.wide.png", "part1_room.it.wide.jpg",
			"hall.jpg", "hall.wide.png", "yard.png", "yard.wide.json", "yard.it.wide.png"
		};
		for (uint i = 0; i < ARRAYSIZE(files); i++)
			touch(dir, files[i]);
		ConfMan.setPath("path", game.getPath(), Common::ConfigManager::kTransientDomain);
		{
			Remaster::AssetPack pack;
			TS_ASSERT(pack.open());
			TS_ASSERT_EQUALS(pack.backgroundPath("part1/room"), "gfx/bg/part1_room");
			TS_ASSERT_EQUALS(pack.backgroundPath("part1/room", true), "gfx/bg/part1_room.wide");
			TS_ASSERT(!pack.wideInfo("yard").hasImage);
			pack.setLanguage("it");
			TS_ASSERT_EQUALS(pack.backgroundPath("part1/room"), "gfx/bg/part1_room.it");
			TS_ASSERT_EQUALS(pack.backgroundPath("part1/room", true), "gfx/bg/part1_room.it.wide");
			// no localized version: the plain one
			TS_ASSERT_EQUALS(pack.backgroundPath("hall"), "gfx/bg/hall");
			TS_ASSERT_EQUALS(pack.backgroundPath("hall", true), "gfx/bg/hall.wide");
			TS_ASSERT_EQUALS(pack.backgroundPath("yard"), "gfx/bg/yard");
			TS_ASSERT(pack.wideInfo("yard").hasImage);
			TS_ASSERT(pack.backgroundPath("cellar").empty());
			pack.setLanguage("fr");
			TS_ASSERT_EQUALS(pack.backgroundPath("part1/room"), "gfx/bg/part1_room");
			TS_ASSERT_EQUALS(pack.backgroundPath("part1/room", true), "gfx/bg/part1_room.wide");
			TS_ASSERT(pack.backgroundPath("yard", true).empty());
		}
		ConfMan.removeKey("path", Common::ConfigManager::kTransientDomain);
		Common::uninstall_null_g_system();
#endif
	}

	static void writePicture(const Common::FSNode &dir, const char *name, int w, int h, uint32 centre, uint32 side, int left) {
		Graphics::Surface s;
		s.create(w, h, argb());
		for (int y = 0; y < h; y++)
			for (int x = 0; x < w; x++)
				*(uint32 *)s.getBasePtr(x, y) = (x < left || x >= w - left) ? side : centre;
		Common::SeekableWriteStream *f = dir.getChild(name).createWriteStream(false);
		Image::writePNG(*f, s);
		f->finalize();
		delete f;
		s.free();
	}

	void test_music_files_and_loops() {
#if NULL_OSYSTEM_IS_AVAILABLE
		Common::install_null_g_system();
		Common::FSNode game(Common::Path("test/remaster.tmp"));
		if (!game.exists())
			game.createDirectory();
		Common::FSNode dir = game.getChild("remaster");
		if (!dir.exists())
			dir.createDirectory();
		dir = dir.getChild("music");
		if (!dir.exists())
			dir.createDirectory();
		touch(dir, "theme.ogg");
		touch(dir, "night.mp3");
		Common::SeekableWriteStream *f = dir.getChild("loops.tsv").createWriteStream(false);
		f->writeString("other\t1\t2\ntheme\t3000\t97118\n");
		delete f;
		ConfMan.setPath("path", game.getPath(), Common::ConfigManager::kTransientDomain);
		{
			Remaster::AssetPack pack;
			TS_ASSERT(pack.open());
			uint32 from = 1, to = 1;
			TS_ASSERT_EQUALS(pack.musicPath("THEME", from, to), "music/theme");
			TS_ASSERT_EQUALS(from, 3000u);
			TS_ASSERT_EQUALS(to, 97118u);
			TS_ASSERT_EQUALS(pack.musicPath("night", from, to), "music/night");	// no line: the whole piece
			TS_ASSERT_EQUALS(from, 0u);
			TS_ASSERT_EQUALS(to, 0u);
			TS_ASSERT(pack.musicPath("silence", from, to).empty());
		}
		ConfMan.removeKey("path", Common::ConfigManager::kTransientDomain);
#endif
	}

	void test_backgrounds_decoded_once() {
#if NULL_OSYSTEM_IS_AVAILABLE && defined(USE_PNG)
		Common::install_null_g_system();
		Common::FSNode game(Common::Path("test/remaster.tmp"));
		Common::FSNode dir = game;
		const char *const sub[] = { "remaster", "gfx", "bg" };
		for (uint i = 0; i <= ARRAYSIZE(sub); i++) {
			if (!dir.exists())
				dir.createDirectory();
			if (i < ARRAYSIZE(sub))
				dir = dir.getChild(sub[i]);
		}
		const uint32 kCentre = 0xff204060, kSide = 0xff806040, kOther = 0xff00ff00;
		const char *const names[] = { "a", "b", "c", "d" };
		for (uint i = 0; i < ARRAYSIZE(names); i++) {
			Common::String n = names[i];
			writePicture(dir, (n + ".png").c_str(), 8, 4, kOther, kOther, 0);
			writePicture(dir, (n + ".wide.png").c_str(), 12, 4, kCentre, kSide, 2);
			Common::SeekableWriteStream *f = dir.getChild(n + ".wide.json").createWriteStream(false);
			f->writeString("{\"left\": 1, \"right\": 1}");
			f->finalize();
			delete f;
		}
		writePicture(dir, "d.it.png", 8, 4, kOther, kOther, 0);	// translated, its wide version is not
		ConfMan.setPath("path", game.getPath(), Common::ConfigManager::kTransientDomain);
		{
			Remaster::AssetPack pack;
			TS_ASSERT(pack.open());
			Remaster::Compositor comp(pack, 2, 4, 2, argb());
			comp.setMaxExtension(1, 1);
			byte pal[768];
			makePalette(pal);
			comp.setPalette(pal, 0, 256);
			Graphics::Surface bg;
			bg.create(4, 2, Graphics::PixelFormat::createFormatCLUT8());
			memset(bg.getPixels(), 9, 8);
			comp.setBackground("a", bg, pal, 0, 0, true);
			TS_ASSERT_EQUALS(comp.decodedPictures(), 1u);	// only the wide one, its centre is the scene
			comp.beginScene(4, 2);
			const Graphics::Surface &out = comp.compose(bg, 0, 0);
			TS_ASSERT_EQUALS(px(out, 0, 0), kSide);
			TS_ASSERT_EQUALS(px(out, 2, 0), kCentre);
			TS_ASSERT_EQUALS(px(out, 9, 3), kCentre);
			TS_ASSERT_EQUALS(px(out, 11, 3), kSide);
			// a grayscale view: the scene uses one colour of 256, the side areas must not listen to the others
			const byte grey[3] = { 100, 100, 100 };
			TS_ASSERT(!(pal[27] == pal[28] && pal[28] == pal[29]));
			comp.setPalette(grey, 9, 1);
			const Graphics::Surface &g = comp.compose(bg, 0, 0);
			const uint32 side = px(g, 0, 0);
			TS_ASSERT_EQUALS((side >> 16) & 0xff, side & 0xff);
			TS_ASSERT_DIFFERS(side, kSide);
			// most of the scene is almost grey: the coloured part still decides
			byte dull[768];
			memcpy(dull, pal, sizeof(dull));
			dull[60] = 104;
			dull[61] = dull[62] = 100;
			comp.setPalette(dull, 0, 256);
			memset(bg.getPixels(), 20, 5);
			comp.setBackground("a", bg, dull, 0, 0, true);
			comp.beginScene(4, 2);
			comp.setPalette(grey, 9, 1);
			comp.setPalette(grey, 20, 1);
			const uint32 side2 = px(comp.compose(bg, 0, 0), 0, 0);
			TS_ASSERT_EQUALS((side2 >> 16) & 0xff, side2 & 0xff);
			TS_ASSERT_DIFFERS(side2, kSide);
			memset(bg.getPixels(), 9, 8);
			comp.setPalette(pal, 0, 256);
			comp.setBackground("b", bg, pal, 0, 0, true);
			comp.setBackground("a", bg, pal, 0, 0, true);
			comp.setBackground("c", bg, pal, 0, 0, true);
			comp.setBackground("a", bg, pal, 0, 0, true);
			TS_ASSERT_EQUALS(comp.decodedPictures(), 3u);	// coming back is free
			comp.setBackground("d", bg, pal, 0, 0, true);	// b, the oldest, goes
			comp.setBackground("a", bg, pal, 0, 0, true);
			TS_ASSERT_EQUALS(comp.decodedPictures(), 4u);
			comp.setBackground("b", bg, pal, 0, 0, true);
			TS_ASSERT_EQUALS(comp.decodedPictures(), 5u);
			comp.setBackground("a", bg, pal, 0, 0, false);	// 4:3: the plain picture
			TS_ASSERT_EQUALS(comp.decodedPictures(), 6u);
			comp.beginScene(4, 2);
			TS_ASSERT_EQUALS(px(comp.compose(bg, 0, 0), 2, 0), kOther);
			pack.setLanguage("it");
			comp.setBackground("d", bg, pal, 0, 0, true);
			TS_ASSERT_EQUALS(comp.decodedPictures(), 8u);	// a different drawing: both
			comp.beginScene(4, 2);
			const Graphics::Surface &it = comp.compose(bg, 0, 0);
			TS_ASSERT_EQUALS(px(it, 0, 0), kSide);
			TS_ASSERT_EQUALS(px(it, 2, 0), kOther);
			comp.setBackground("nowhere", bg, pal, 0, 0, true);
			TS_ASSERT_EQUALS(comp.decodedPictures(), 8u);
			bg.free();
		}
		ConfMan.removeKey("path", Common::ConfigManager::kTransientDomain);
		Common::uninstall_null_g_system();
#endif
	}

	// sprites: own outline (freeform.tsv), light of the scene (roomlight.tsv), soft edges over what was below
	void test_sprite_outline_light_and_edges() {
#if NULL_OSYSTEM_IS_AVAILABLE && defined(USE_PNG)
		Common::install_null_g_system();
		Common::FSNode game(Common::Path("test/remaster.tmp"));
		Common::FSNode dir = game;
		const char *const sub[] = { "remaster", "gfx", "spr" };
		for (uint i = 0; i <= ARRAYSIZE(sub); i++) {
			if (!dir.exists())
				dir.createDirectory();
			if (i < ARRAYSIZE(sub))
				dir = dir.getChild(sub[i]);
		}
		// three frames of 2x1 pixels, the first pixel transparent (0) in the original
		const byte frames[3][2] = { { 0, 50 }, { 0, 51 }, { 0, 52 } };
		const uint32 kInk = 0xff406080, kHalf = 0x80ff0000;
		byte pal[768], dark[768];
		makePalette(pal);
		for (int i = 0; i < 768; i++)
			dark[i] = pal[i] / 2;
		uint32 key[3];
		Common::SeekableWriteStream *idx = dir.getChild("index.dat").createWriteStream(false);
		idx->writeUint32BE(MKTAG('R', 'S', 'P', 'R'));
		idx->writeUint16LE(1);
		idx->writeUint16LE(2);
		idx->writeUint16LE(1);
		idx->write(pal, 768);
		idx->writeUint32LE(3);
		for (int i = 0; i < 3; i++) {
			key[i] = Remaster::frameKey(frames[i], 2, 1);
			idx->writeUint32LE(key[i]);
			idx->writeUint16LE(0);
			idx->writeUint16LE(2);
			idx->writeUint16LE(1);
			writePicture(dir, (Remaster::keyToString(key[i]) + ".png").c_str(), 4, 2, i == 2 ? kHalf : kInk, kInk, 0);
		}
		idx->finalize();
		delete idx;
		Common::SeekableWriteStream *f = dir.getChild("freeform.tsv").createWriteStream(false);
		f->writeString("# outline\n" + Remaster::keyToString(key[0]) + "\n");
		f->finalize();
		delete f;
		f = dir.getChild("roomlight.tsv").createWriteStream(false);
		f->writeString(Remaster::keyToString(key[1]) + "\n");
		f->finalize();
		delete f;
		ConfMan.setPath("path", game.getPath(), Common::ConfigManager::kTransientDomain);
		{
			Remaster::AssetPack pack;
			TS_ASSERT(pack.open());
			Remaster::Compositor comp(pack, 2, 4, 2, argb());
			comp.setPalette(pal, 0, 256);
			Graphics::Surface bb;
			bb.create(4, 2, Graphics::PixelFormat::createFormatCLUT8());
			memset(bb.getPixels(), 9, 8);
			comp.setBackground("", bb, pal, 0, 0, false);
			comp.beginScene(4, 2);
			uint32 slot = comp.spriteSlot(frames[0], 2, 1, 2, 0);
			TS_ASSERT(slot);
			const byte *shape = comp.slotShape(slot);
			TS_ASSERT(shape);
			TS_ASSERT_EQUALS(shape[0], 50);		// drawn by the picture, follows its neighbour
			TS_ASSERT_EQUALS(shape[1], 50);
			TS_ASSERT_EQUALS(comp.slotShape(comp.spriteSlot(frames[1], 2, 1, 2, 0)), (const byte *)nullptr);
			comp.setClassic(true);
			TS_ASSERT_EQUALS(comp.slotShape(slot), (const byte *)nullptr);
			comp.setClassic(false);

			// half transparent picture: over the pixel that was there (9), not over its own (52)
			slot = comp.spriteSlot(frames[2], 2, 1, 2, 0);
			byte *p = (byte *)bb.getPixels();
			p[1] = 52;
			comp.ids()[1] = (slot << 20) | (1 << 10);
			comp.under()[1] = Remaster::Compositor::kUnder | 9;
			byte a, r, g, b;
			argb().colorToARGB(px(comp.compose(bb, 0, 0), 2, 0), a, r, g, b);
			TS_ASSERT_EQUALS(r, (255 * 128 + 9 * 127) / 255);
			TS_ASSERT_EQUALS(g, 246 * 127 / 255);

			// a scene half as bright: the picture is darkened alike, and a fade still applies on top
			comp.setPalette(dark, 0, 256);
			comp.setBackground("", bb, dark, 0, 0, false);
			comp.beginScene(4, 2);
			p[1] = 51;
			slot = comp.spriteSlot(frames[1], 2, 1, 2, 0);
			TS_ASSERT(slot);
			comp.ids()[1] = (slot << 20) | (1 << 10);
			argb().colorToARGB(px(comp.compose(bb, 0, 0), 2, 0), a, r, g, b);
			TS_ASSERT_DELTA((int)r, 0x20, 1);
			TS_ASSERT_DELTA((int)g, 0x30, 1);
			TS_ASSERT_DELTA((int)b, 0x40, 3);
			// back in the first scene: as painted
			comp.setPalette(pal, 0, 256);
			comp.setBackground("", bb, pal, 0, 0, false);
			comp.beginScene(4, 2);
			slot = comp.spriteSlot(frames[1], 2, 1, 2, 0);
			comp.ids()[1] = (slot << 20) | (1 << 10);
			TS_ASSERT_EQUALS(px(comp.compose(bb, 0, 0), 2, 0), kInk);
			bb.free();
		}
		ConfMan.removeKey("path", Common::ConfigManager::kTransientDomain);
		Common::uninstall_null_g_system();
#endif
	}

	// a movement with poses in between (fluid.tsv): two frames of the game, four pictures, two ticks each frame
	void test_fluid_movement() {
#if NULL_OSYSTEM_IS_AVAILABLE && defined(USE_PNG)
		Common::install_null_g_system();
		Common::FSNode game(Common::Path("test/remaster_fluid.tmp"));
		Common::FSNode dir = game, spr = game;
		const char *const sub[] = { "remaster", "gfx", "spr", "fluid" };
		for (uint i = 0; i <= ARRAYSIZE(sub); i++) {
			if (!dir.exists())
				dir.createDirectory();
			if (i == 3)
				spr = dir;
			if (i < ARRAYSIZE(sub))
				dir = dir.getChild(sub[i]);
		}
		const byte frames[2][6] = { { 0, 0, 50, 0, 0, 0 }, { 0, 0, 51, 0, 0, 0 } };
		byte pal[768];
		makePalette(pal);
		Common::SeekableWriteStream *idx = spr.getChild("index.dat").createWriteStream(false);
		idx->writeUint32BE(MKTAG('R', 'S', 'P', 'R'));
		idx->writeUint16LE(1);
		idx->writeUint16LE(2);
		idx->writeUint16LE(1);
		idx->write(pal, 768);
		idx->writeUint32LE(2);
		Common::String lines, flags;
		for (int i = 0; i < 2; i++) {
			const uint32 key = Remaster::frameKey(frames[i], 6, 1);
			idx->writeUint32LE(key);
			idx->writeUint16LE(0);
			idx->writeUint16LE(6);
			idx->writeUint16LE(1);
			writePicture(spr, (Remaster::keyToString(key) + ".png").c_str(), 12, 2, 0xff000000, 0xff000000, 0);
			lines += Remaster::keyToString(key) + Common::String::format("\twalk\t4\t%d\n", i * 2);
			flags += Remaster::keyToString(key) + "\n";
		}
		idx->finalize();
		delete idx;
		// picture n is one colour, 0x10 * (n + 1), all over
		for (int n = 0; n < 4; n++) {
			const uint32 c = 0xff000000 | (0x10 * (n + 1));
			writePicture(dir, Common::String::format("walk-%02d.png", n).c_str(), 12, 2, c, c, 0);
		}
		const char *const names[] = { "fluid.tsv", "freeform.tsv" };
		for (int i = 0; i < 2; i++) {
			Common::SeekableWriteStream *f = spr.getChild(names[i]).createWriteStream(false);
			f->writeString(i ? flags : lines);
			f->finalize();
			delete f;
		}
		ConfMan.setPath("path", game.getPath(), Common::ConfigManager::kTransientDomain);
		{
			Remaster::AssetPack pack;
			TS_ASSERT(pack.open());
			Remaster::Compositor comp(pack, 2, 20, 1, argb());
			comp.setPalette(pal, 0, 256);
			Graphics::Surface bb;
			bb.create(20, 1, Graphics::PixelFormat::createFormatCLUT8());
			comp.setBackground("", bb, pal, 0, 0, false);
			// what the engine does in a tick: the frame, a pixel to the right each time
			int seen[8][2], left[8][2];
			for (int tick = 0; tick < 8; tick++) {
				memset(bb.getPixels(), 9, 20);
				comp.beginScene(20, 1);
				const int x0 = 2 + tick;
				const uint32 slot = comp.spriteSlot(frames[(tick / 2) & 1], 6, 1, 6, 0);
				TS_ASSERT(slot);
				const byte *shape = comp.slotShape(slot);
				TS_ASSERT(shape);
				for (int x = 0; x < 6; x++) {
					TS_ASSERT_DIFFERS(shape[x], 0);		// room for every picture
					comp.ids()[x0 + x] = (slot << 20) | (x << 10);
					comp.under()[x0 + x] = Remaster::Compositor::kUnder | 9;
					((byte *)bb.getPixels())[x0 + x] = shape[x];
					comp.placeSlot(slot, x0, 0);
				}
				comp.tickFluid(false);
				TS_ASSERT_EQUALS(comp.fluidRunning(), tick > 0);
				for (int half = 0; half < 2; half++) {
					comp.setFluidTime(half ? 256 : 0);
					const Graphics::Surface &out = comp.compose(bb, 0, 0);
					const uint32 ground = argb().RGBToColor(9, 246, 4);
					int l = 0;
					while (l < out.w && px(out, l, 0) == ground)
						l++;
					left[tick][half] = l;
					seen[tick][half] = l < out.w ? (px(out, MIN(l + 4, out.w - 1), 0) & 0xff) / 0x10 - 1 : -1;
				}
			}
			for (int tick = 5; tick < 8; tick++) {
				TS_ASSERT_EQUALS(seen[tick][1], tick % 4);				// a pose of its own at every tick
				TS_ASSERT_EQUALS(seen[tick][0], seen[tick - 1][1]);		// and it goes on from the one before
				TS_ASSERT_EQUALS(left[tick][1], (2 + tick) * 2);			// where the game has it at the end of the tick
			}
			// another scene: nothing to go on from
			comp.tickFluid(true);
			TS_ASSERT(!comp.fluidRunning());
			bb.free();
		}
		ConfMan.removeKey("path", Common::ConfigManager::kTransientDomain);
		Common::uninstall_null_g_system();
#endif
	}

	// 4:3 games take people away just outside their border and put the next ones there: the side areas show that place
	static bool pillarAtTheEnd(void *, int x, int, int depth) { return x == 19 && depth < 2; }

	void test_coming_in_and_going_out() {
#if NULL_OSYSTEM_IS_AVAILABLE && defined(USE_PNG)
		Common::install_null_g_system();
		const char *const dirs[] = { "", "/remaster", "/remaster/gfx", "/remaster/gfx/spr", "/remaster/gfx/bg" };
		for (uint i = 0; i < ARRAYSIZE(dirs); i++) {
			Common::FSNode d(Common::Path(Common::String("test/remaster_sides.tmp") + dirs[i], '/'));
			if (!d.exists())
				d.createDirectory();
		}
		Common::FSNode game(Common::Path("test/remaster_sides.tmp"));
		Common::FSNode spr = game.getChild("remaster").getChild("gfx").getChild("spr"), bg = game.getChild("remaster").getChild("gfx").getChild("bg");
		const byte frame[4] = { 50, 50, 50, 50 };
		byte pal[768];
		makePalette(pal);
		const uint32 key = Remaster::frameKey(frame, 4, 1), kInk = 0xff102030;
		Common::SeekableWriteStream *f = spr.getChild("index.dat").createWriteStream(false);
		f->writeUint32BE(MKTAG('R', 'S', 'P', 'R'));
		f->writeUint16LE(1);
		f->writeUint16LE(2);
		f->writeUint16LE(1);
		f->write(pal, 768);
		f->writeUint32LE(1);
		f->writeUint32LE(key);
		f->writeUint16LE(0);
		f->writeUint16LE(4);
		f->writeUint16LE(1);
		f->finalize();
		delete f;
		writePicture(spr, (Remaster::keyToString(key) + ".png").c_str(), 8, 2, kInk, kInk, 0);
		const uint32 kGround = 0xff808080;
		writePicture(bg, "room.wide.png", (4 + 20 + 4) * 2, 2, kGround, kGround, 0);
		f = bg.getChild("room.wide.json").createWriteStream(false);
		f->writeString("{\"left\": 4, \"right\": 4}");
		f->finalize();
		delete f;
		ConfMan.setPath("path", game.getPath(), Common::ConfigManager::kTransientDomain);
		{
			Remaster::AssetPack pack;
			TS_ASSERT(pack.open());
			Remaster::Compositor comp(pack, 2, 20, 1, argb());
			comp.setMaxExtension(4, 4);
			comp.setPalette(pal, 0, 256);
			Graphics::Surface bb;
			bb.create(20, 1, Graphics::PixelFormat::createFormatCLUT8());
			memset(bb.getPixels(), 9, 20);
			comp.setBackground("room", bb, pal, 0, 0, true);
			int who = 0, left[64], n = 0;
			// it waits outside at 20 for three ticks, goes to -3 a pixel at a time, then the game takes it away
			for (int tick = 0; tick < 44; tick++, n++) {
				const int x = 20 - MAX(0, tick - 3);
				memset(bb.getPixels(), 9, 20);
				comp.beginScene(20, 1);
				if (x >= -3) {
					const uint32 slot = comp.spriteSlot(frame, 4, 1, 4, 0);
					TS_ASSERT(slot);
					comp.placeActor(&who, slot, x, 0);
					for (int i = 0; i < 4; i++) {
						if (x + i < 0 || x + i >= 20)
							continue;
						comp.ids()[x + i] = (slot << 20) | (i << 10);
						comp.under()[x + i] = Remaster::Compositor::kUnder | 9;
						((byte *)bb.getPixels())[x + i] = 50;
					}
				}
				comp.tickActors(true, tick == 0 && false);
				comp.setFluidTime(256);
				const Graphics::Surface &out = comp.compose(bb, 0, 0);
				int l = 0;
				while (l < out.w && px(out, l, 0) != kInk)
					l++;
				left[n] = l == out.w ? 999 : l;
			}
			TS_ASSERT_EQUALS(left[2], 999);				// waiting for its turn: nobody has to see it
			TS_ASSERT(left[5] >= 50 && left[5] < 56);	// it comes in from the edge of the wide picture...
			for (int i = 5; i < 40 && left[i + 1] != 999; i++)
				TS_ASSERT(left[i] - left[i + 1] >= 0 && left[i] - left[i + 1] <= 4);	// ...with no jumps
			TS_ASSERT_EQUALS(left[20], (4 + 20 - 17) * 2);	// and is soon where the game has it
			TS_ASSERT(left[27] < 8);						// gone for the game, it goes on
			TS_ASSERT_EQUALS(left[43], 999);				// until it is out of sight
			// a pillar in front of the last column goes on in the side area, but only for what is behind it
			comp.setCover(&pillarAtTheEnd, nullptr);
			for (int depth = 1; depth <= 3; depth += 2) {
				comp.tickActors(true, true);
				Graphics::Surface out;
				for (int tick = 0; tick < 3; tick++) {
					memset(bb.getPixels(), 9, 20);
					comp.beginScene(20, 1);
					comp.placeActor(&who, comp.spriteSlot(frame, 4, 1, 4, 0), 19 - tick % 2, 0, depth);
					comp.tickActors(true, tick == 0);
					comp.setFluidTime(256);
					out = comp.compose(bb, 0, 0);
				}
				TS_ASSERT_EQUALS(px(out, (4 + 20) * 2 + 1, 0) == kInk, depth == 3);
			}
			// water: two colours change place, the picture stays and only its brightness moves
			comp.setPalette(pal, 0, 256);
			memset(bb.getPixels(), 40, 20);
			byte turn[28] = { 0 };		// the water goes on in the first two columns of the left side area
			turn[0] = turn[1] = 40;
			f = bg.getChild("room.wide.turn").createWriteStream(false);
			f->write(turn, 28);
			f->finalize();
			delete f;
			comp.setBackground("room", bb, pal, 0, 0, true);
			for (int turned = 0; turned < 2; turned++) {
				byte now[768];
				memcpy(now, pal, 768);
				if (turned) {
					memcpy(now + 40 * 3, pal + 90 * 3, 3);
					memcpy(now + 90 * 3, pal + 40 * 3, 3);
				}
				comp.setPalette(now, 0, 256);
				comp.beginScene(20, 1);
				comp.tickActors(true, true);
				comp.setFluidTime(256);
				const Graphics::Surface &out = comp.compose(bb, 0, 0);
				const uint32 c = px(out, 30, 0);
				TS_ASSERT_EQUALS(px(out, 1, 0), c);
				TS_ASSERT_EQUALS(px(out, 6, 0), kGround);
				if (!turned)
					TS_ASSERT_EQUALS(c, kGround);
				if (turned)
					TS_ASSERT_EQUALS((c >> 16) & 0xff, (uint32)(0x80 * ((90 + 96) * 256 / (40 + 96)) >> 8));
			}
			// a scene cut in a shape on black, painted whole in HD: in a fade the parts that were black go with the others
			pal[7 * 3] = pal[7 * 3 + 1] = pal[7 * 3 + 2] = 0;
			comp.setPalette(pal, 0, 256);
			memset(bb.getPixels(), 9, 20);
			memset(bb.getPixels(), 7, 5);
			comp.setBackground("room", bb, pal, 0, 0, true);
			for (int faded = 0; faded < 2; faded++) {
				byte now[768];
				for (int i = 0; i < 768; i++)
					now[i] = faded ? 0 : pal[i];
				comp.setPalette(now, 0, 256);
				comp.beginScene(20, 1);
				comp.tickActors(true, true);
				comp.setFluidTime(256);
				const Graphics::Surface &out = comp.compose(bb, 0, 0);
				for (int i = 0; i < 3; i++)		// a side area, a part that was black, one that was not
					TS_ASSERT_EQUALS(px(out, i == 0 ? 2 : i == 1 ? 12 : 30, 0), faded ? 0xff000000 : kGround);
			}
			bb.free();
		}
		ConfMan.removeKey("path", Common::ConfigManager::kTransientDomain);
		Common::uninstall_null_g_system();
#endif
	}

	// composing only what changed must give the same picture as composing everything
	void test_partial_frames() {
		Remaster::AssetPack pack;
		Remaster::Compositor kept(pack, 3, 16, 10, argb());
		kept.setAspect(1.2f);
		kept.setMaxExtension(2, 2);
		byte pal[768];
		makePalette(pal);
		kept.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(20, 12, Graphics::PixelFormat::createFormatCLUT8());
		memset(bb.getPixels(), 7, 20 * 12);
		uint32 seed = 1;
		int differ = 0, partial = 0;
		for (int n = 0; n < 60; n++) {
			for (int k = 0; k < n % 4; k++) {
				seed = seed * 1103515245 + 12345;
				((byte *)bb.getPixels())[(seed >> 8) % (20 * 12)] = (byte)(seed >> 24);
			}
			if (n % 20 == 19)
				kept.setClassic(!kept.classic());
			const int sx = n < 30 ? 0 : (n / 10) * 100, sy = n < 45 ? 0 : 1;
			kept.beginScene(20, 12);
			const Graphics::Surface &a = kept.compose(bb, sx, sy);
			partial += kept.changedRows().second - kept.changedRows().first < a.h;
			Remaster::Compositor fresh(pack, 3, 16, 10, argb());
			fresh.setAspect(1.2f);
			fresh.setMaxExtension(2, 2);
			fresh.setPalette(pal, 0, 256);
			fresh.setClassic(kept.classic());
			fresh.beginScene(20, 12);
			const Graphics::Surface &b = fresh.compose(bb, sx, sy);
			for (int y = 0; y < a.h; y++)
				differ += memcmp(a.getBasePtr(0, y), b.getBasePtr(0, y), a.w * 4) != 0;
		}
		TS_ASSERT_EQUALS(differ, 0);
		TS_ASSERT(partial > 20);
		bb.free();
	}

	void test_smooth_scroll_subpixel() {
		Remaster::AssetPack pack;
		Remaster::Compositor comp(pack, 3, 2, 1, argb());
		byte pal[768];
		makePalette(pal);
		comp.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(4, 1, Graphics::PixelFormat::createFormatCLUT8());
		byte *p = (byte *)bb.getPixels();
		p[0] = 1; p[1] = 2; p[2] = 3; p[3] = 4;
		comp.beginScene(4, 1);
		Graphics::PixelFormat f = argb();
		// scroll 1 + 1/3 pixel: the output starts one HD pixel into game column 1
		const Graphics::Surface &out = comp.compose(bb, 256 + 86, 0);
		TS_ASSERT_EQUALS(px(out, 0, 0), f.RGBToColor(2, 253, 1));
		TS_ASSERT_EQUALS(px(out, 2, 0), f.RGBToColor(3, 252, 1));
		bb.free();
	}

	// games made for non-square pixels: rows stretched by pixelAspect
	void test_aspect_output_size_and_16_9() {
		Remaster::AssetPack pack;
		Remaster::Compositor comp(pack, 3, 320, 200, argb());
		TS_ASSERT_EQUALS(comp.outputHeight(), 600);
		comp.setAspect(1.2f);
		TS_ASSERT(comp.stretched());
		TS_ASSERT_EQUALS(comp.outputWidth(), 960);
		TS_ASSERT_EQUALS(comp.outputHeight(), 720);
		// 16:9: the view grows with the stretched height
		TS_ASSERT_EQUALS(Remaster::Compositor::sideExtension(320, 200, 1.0f), 18);
		TS_ASSERT_EQUALS(Remaster::Compositor::sideExtension(320, 200, 1.2f), 54);
		TS_ASSERT_EQUALS(Remaster::Compositor::sideExtension(640, 480, 1.0f), 107);
		// a phone: the same bands hold the 16:9 view
		TS_ASSERT_EQUALS(Remaster::Compositor::sideExtension(640, 400, 1.2f, 20.0f / 9.0f), 214);
		TS_ASSERT_EQUALS(Remaster::Compositor::sideExtension(640, 400, 1.2f), 107);
		TS_ASSERT_EQUALS(Remaster::Compositor::sideExtension(320, 200, 1.0f, 4.0f / 3.0f), 0);
		comp.setMaxExtension(54, 54);
		TS_ASSERT_EQUALS(comp.outputWidth(), 1284);
		TS_ASSERT_DELTA((double)comp.outputWidth() / comp.outputHeight(), 16.0 / 9.0, 0.01);
		byte pal[768];
		makePalette(pal);
		comp.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(320, 200, Graphics::PixelFormat::createFormatCLUT8());
		memset(bb.getPixels(), 7, 320 * 200);
		comp.beginScene(320, 200);
		const Graphics::Surface &out = comp.compose(bb, 0, 0);
		TS_ASSERT_EQUALS(out.w, 1284);
		TS_ASSERT_EQUALS(out.h, 720);
		Graphics::PixelFormat f = argb();
		TS_ASSERT_EQUALS(px(out, 54 * 3, 0), f.RGBToColor(7, 248, 3));
		TS_ASSERT_EQUALS(px(out, 1284 - 54 * 3 - 1, 719), f.RGBToColor(7, 248, 3));
		TS_ASSERT_EQUALS(px(out, 0, 360), f.RGBToColor(0, 0, 0));	// band
		bb.free();
	}

	void test_aspect_rows_filtered() {
		Remaster::AssetPack pack;
		Remaster::Compositor comp(pack, 3, 2, 5, argb());
		comp.setAspect(1.2f);	// 5 rows x 3 x 1.2 = 18
		byte pal[768];
		makePalette(pal);
		comp.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(2, 5, Graphics::PixelFormat::createFormatCLUT8());
		for (int y = 0; y < 5; y++)
			memset(bb.getBasePtr(0, y), 10 * (y + 1), 2);
		comp.beginScene(2, 5);
		Graphics::PixelFormat f = argb();
		for (int classic = 0; classic < 2; classic++) {
			comp.setClassic(classic != 0);
			const Graphics::Surface &out = comp.compose(bb, 0, 0);
			TS_ASSERT_EQUALS(out.w, 6);
			TS_ASSERT_EQUALS(out.h, 18);
			// game row 0 covers output rows [0, 3.6): three plain rows, then one blended row
			for (int y = 0; y < 3; y++)
				TS_ASSERT_EQUALS(px(out, 1, y), f.RGBToColor(10, 245, 5));
			// row 3 = source rows 2 (weight 9) and 3 (weight 6): red (9 * 10 + 6 * 20) / 15
			TS_ASSERT_EQUALS(px(out, 1, 3), f.RGBToColor(14, 241, 7));
			for (int y = 4; y < 7; y++)
				TS_ASSERT_EQUALS(px(out, 5, y), f.RGBToColor(20, 235, 10));
			TS_ASSERT_EQUALS(px(out, 0, 17), f.RGBToColor(50, 205, 25));
			// every row is a weighted mean of neighbours: red never decreases going down
			for (int y = 1; y < 18; y++)
				TS_ASSERT_LESS_THAN_EQUALS(px(out, 2, y - 1) >> 16 & 0xff, px(out, 2, y) >> 16 & 0xff);
		}
		bb.free();
	}

	void test_aspect_mouse() {
		Remaster::AssetPack pack;
		for (int wide = 0; wide < 2; wide++) {
			for (int classic = 0; classic < 2; classic++) {
				Remaster::Compositor comp(pack, 3, 320, 200, argb());
				comp.setAspect(1.2f);
				if (wide)
					comp.setMaxExtension(54, 54);
				comp.setClassic(classic != 0);
				Graphics::Surface bb;
				bb.create(320, 200, Graphics::PixelFormat::createFormatCLUT8());
				memset(bb.getPixels(), 1, 320 * 200);
				comp.beginScene(320, 200);
				comp.compose(bb, 0, 0);
				const int L = wide ? 54 * 3 : 0;
				// extremes and centre
				TS_ASSERT_EQUALS(comp.toGame(Common::Point(L, 0), 0), Common::Point(0, 0));
				TS_ASSERT_EQUALS(comp.toGame(Common::Point(L + 959, 719), 0), Common::Point(319, 199));
				TS_ASSERT_EQUALS(comp.toGame(Common::Point(L + 480, 360), 0), Common::Point(160, 100));
				// no jumps: every output row maps to the same or the next game row, 3 or 4 rows each
				int prev = 0, run = 0;
				for (int Y = 0; Y < 720; Y++) {
					int y = comp.toGame(Common::Point(L + 10, Y), 0).y;
					TS_ASSERT(y == prev || y == prev + 1);
					if (y != prev) {
						TS_ASSERT(run == 3 || run == 4);
						run = 0;
					}
					prev = y;
					run++;
				}
				TS_ASSERT_EQUALS(prev, 199);
				// and back: game -> screen -> game
				for (int y = 0; y < 200; y++)
					for (int x = 0; x < 320; x += 53) {
						Common::Point s = comp.toScreen(Common::Point(x, y));
						TS_ASSERT_EQUALS(comp.toGame(s, 0), Common::Point(x, y));
					}
				TS_ASSERT_EQUALS(comp.toScreen(Common::Point(0, 0)), Common::Point(L + 1, 1));
				TS_ASSERT_EQUALS(comp.toScreen(Common::Point(319, 199)), Common::Point(L + 958, 718));
				bb.free();
			}
		}
	}

	void test_square_pixels_unchanged() {
		Remaster::AssetPack pack;
		Remaster::Compositor a(pack, 3, 4, 3, argb()), b(pack, 3, 4, 3, argb());
		b.setAspect(1.0f);
		TS_ASSERT(!b.stretched());
		TS_ASSERT_EQUALS(b.outputHeight(), 9);
		byte pal[768];
		makePalette(pal);
		a.setPalette(pal, 0, 256);
		b.setPalette(pal, 0, 256);
		Graphics::Surface bb;
		bb.create(4, 3, Graphics::PixelFormat::createFormatCLUT8());
		byte *p = (byte *)bb.getPixels();
		for (int i = 0; i < 12; i++)
			p[i] = (byte)((i * 37) % 7);
		a.beginScene(4, 3);
		b.beginScene(4, 3);
		const Graphics::Surface &oa = a.compose(bb, 0, 0);
		const Graphics::Surface &ob = b.compose(bb, 0, 0);
		TS_ASSERT_EQUALS(oa.h, 9);
		TS_ASSERT_EQUALS(ob.h, 9);
		for (int y = 0; y < 9; y++)
			for (int x = 0; x < 12; x++)
				TS_ASSERT_EQUALS(px(oa, x, y), px(ob, x, y));
		for (int y = 0; y < 3; y++)
			for (int x = 0; x < 4; x++) {
				Common::Point s = b.toScreen(Common::Point(x, y));
				TS_ASSERT_EQUALS(s, Common::Point(x * 3 + 1, y * 3 + 1));
				TS_ASSERT_EQUALS(b.toGame(s, 0), Common::Point(x, y));
			}
		bb.free();
	}
};
