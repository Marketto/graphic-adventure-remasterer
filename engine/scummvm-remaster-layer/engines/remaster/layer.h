/* ScummVM - Graphic Adventure Engine
 *
 * ScummVM is the legal property of its developers, whose names
 * are too numerous to list here. Please refer to the COPYRIGHT
 * file distributed with this source distribution.
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 *
 */

#ifndef ENGINES_REMASTER_LAYER_H
#define ENGINES_REMASTER_LAYER_H

#include "audio/mixer.h"
#include "common/events.h"
#include "common/file.h"
#include "common/hashmap.h"
#include "common/str-enc.h"
#include "common/str.h"
#include "graphics/surface.h"

#include "engines/remaster/assetpack.h"
#include "engines/remaster/compositor.h"
#include "engines/remaster/keys.h"

namespace Remaster {

/**
 * Remaster Layer: HD graphics, 16:9, smooth scrolling, corrected/translated
 * texts and recorded voices for 8-bit adventure engines, switchable to the
 * original at any moment (F8 by default).
 *
 * Integration (see engine/scummvm-remaster-layer/INTEGRAZIONE.md):
 *   init     Layer *l = Layer::create(desc); if (!l) initGraphics(w, h);
 *   scene    l->setBackground(name, bg8, rgb, x, y);
 *   palette  l->setPalette(rgb, start, n) instead of the PaletteManager
 *   frame    l->beginScene(bbW, bbH); blitters: l->beginSprite(...); l->spriteShape(); l->mark(...)
 *   texts    if (!l->addText(font, x, y, s, color, outline, boxW)) <draw as before>
 *   show     l->present(bb8, scrollX, scrollY); l->pace(tickMs) instead of delayMillis
 *   input    for every polled event: if (l->handleEvent(ev)) continue;
 *            l->warpMouse(x, y) instead of g_system->warpMouse, l->setCursor(...) for the cursors
 *   strings  s = l->text(original); l->playVoice(original)
 */
class Layer {
public:
	struct Desc {
		Common::String gameId;
		int screenW = 320, screenH = 200;
		/**
		 * Pixel height / width on the monitor the game was made for. 1.0: square pixels
		 * (320x200 -> 18 px per side in 16:9). 1.2: 320x200 shown at 4:3; the rows are then
		 * stretched (320x200 at scale 3 -> 960x720, 54 px per side in 16:9) unless
		 * remaster_aspect=false.
		 */
		float pixelAspect = 1.0f;
		Common::CodePage codePage = Common::kDos850;
		Common::String language;			///< "it", "en"... (empty: from the ScummVM settings)
	};

	/**
	 * Initializes the graphics mode when a remaster pack is installed and the
	 * remaster is enabled; returns nullptr otherwise (the engine then calls
	 * initGraphics() as usual).
	 */
	static Layer *create(const Desc &desc);
	~Layer();

	bool classic() const { return _comp->classic(); }
	void setClassic(bool c);
	void toggle();
	int scale() const { return _comp->scale(); }

	// --- graphics -------------------------------------------------------
	void setPalette(const byte *rgb, uint start, uint num);
	void setBackground(const Common::String &scene, const Graphics::Surface &bg8, const byte *rgb, int bgX = 0, int bgY = 0);
	void beginScene(int bbW, int bbH);
	/** call before blitting a sprite frame; returns its slot (0: drawn as original) */
	uint32 beginSprite(const byte *pixels, int w, int h, int pitch, byte transparent);
	/**
	 * After beginSprite(): the pixels to blit, w x h without padding, for a sprite whose HD picture has
	 * its own outline (freeform.tsv); nullptr: blit the original frame. Valid until the next beginScene()
	 */
	const byte *spriteShape() const { return _comp->slotShape(_slot); }
	/**
	 * call for every pixel the blitter writes: (x, y) in the back buffer, (sx, sy) in the frame;
	 * under: the back buffer pixel about to be overwritten (soft edges blend over it), -1 if not known
	 */
	inline void mark(int x, int y, int sx, int sy, int under = -1) {
		if (!_ids || x < 0 || y < 0 || x >= _idW || y >= _idH)
			return;
		uint32 &top = _ids[y * _idW + x];
		_under[y * _idW + x] = top ? top : (under >= 0 ? Compositor::kUnder | under : 0);
		_comp->placeSlot(_slot, x - sx, y - sy);
		top = (_slot && sx < 1024 && sy < 1024) ? ((_slot << 20) | (sx << 10) | sy) : 0;
	}
	void endSprite() { _slot = 0; }
	/**
	 * after beginSprite(), for the people and things of the scene (not for the interface): where the first pixel of the frame goes in the
	 * back buffer, also when the blitter will clip all of it. actor stays the same from a frame to the next: the address of the object will do
	 */
	void placeSprite(const void *actor, int x, int y, int depth = -1);
	/** what is in front of a thing of that depth, asked for the places of the original picture: see Compositor::CoverProc */
	void setCover(Compositor::CoverProc proc, void *engine) { _comp->setCover(proc, engine); }
	/** false while the scene stands still for a dialogue, the inventory, a menu */
	void setSceneRunning(bool on) { _running = on; }
	/** the engine copied plain pixels over an area (no sprite): forget the sprite ids there */
	void clearArea(int x, int y, int w, int h);

	int font(const Common::String &name);
	/** true if drawn in HD (the engine must then skip its own rasterization) */
	bool addText(int font, int x, int y, const Common::String &s, byte color, byte outline = 0, int boxW = 0);

	void present(const Graphics::Surface &bb8, int scrollX, int scrollY);
	/** wait for the next logic tick, presenting meanwhile what lies in between: scrolling and movements with more poses (fluid.tsv) */
	void pace(uint32 tickMs);

	// --- input ----------------------------------------------------------
	/** toggle key and mouse remapping; true when the event was consumed */
	bool handleEvent(Common::Event &ev);
	/** g_system->warpMouse() with engine screen coordinates */
	void warpMouse(int x, int y);
	/** CursorMan.replaceCursor() for an 8-bit cursor of the game, enlarged like the rest of the screen */
	void setCursor(const byte *pixels, int w, int h, int hotX, int hotY, byte keyColor);
	bool aspectCorrected() const { return _aspect; }

	// --- music ------------------------------------------------------------
	/**
	 * Recorded version of a piece, repeated for ever. The engine keeps playing its own music too and
	 * silences it while musicReplaced(): so the toggle key changes the music at once, both ways.
	 */
	bool playMusic(const Common::String &name);
	void stopMusic();
	void pauseMusic(bool pause);
	/** the recorded piece is the one to hear now (false in classic mode or without a recording) */
	bool musicReplaced() const;

	// --- texts and voices -------------------------------------------------
	/** corrected or translated string in the game code page (original in classic mode) */
	Common::String text(const Common::String &original, const char *kind = "", const char *location = "", const char *speaker = "", int boxW = 0);
	bool playVoice(const Common::String &original);
	void stopVoice();
	bool isVoicePlaying() const;

private:
	Layer(const Desc &desc, AssetPack *pack, int scale, const Graphics::PixelFormat &fmt);

	Desc _desc;
	AssetPack *_pack;
	Compositor *_comp;
	Graphics::PixelFormat _fmt;
	bool _widescreen;
	bool _aspect;
	bool _smooth;
	bool _voices;
	int _toggleKey;
	Common::String _lang;

	uint32 *_ids = nullptr;
	uint32 *_under = nullptr;
	int _idW = 0, _idH = 0;
	uint32 _slot = 0;
	int _spriteW = 0, _spriteH = 0;
	Common::String _scene;

	// smooth scrolling
	const Graphics::Surface *_bb = nullptr;
	int _scrollFrom = 0, _scrollTo = 0, _scrollY = 0;
	uint32 _tickStart = 0;
	bool _paced = false;
	bool _running = true;
	bool _cut = true;			// another scene: nothing goes on from the one before
	uint32 _showMs = 0;			// what the last picture cost
	void show(int scrollX256);

	Audio::SoundHandle _voice;
	Audio::SoundHandle _music;
	bool _musicOn;
	bool _musicPaused = false;
	void updateMusic();

	// developer dump (remaster_dump=<folder>)
	Common::String _dumpDir;
	Common::HashMap<uint32, bool> _dumped;
	Common::DumpFile *_textDump = nullptr;
	byte _pal[768];
	void dumpRaw(const Common::String &file, const byte *pixels, int w, int h, int pitch, byte transparent, const byte *pal);
	void dumpText(const Common::String &original, const char *kind, const char *location, const char *speaker, int boxW);
};

} // End of namespace Remaster

#endif
