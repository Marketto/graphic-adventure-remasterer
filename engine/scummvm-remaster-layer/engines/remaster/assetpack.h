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

#ifndef ENGINES_REMASTER_ASSETPACK_H
#define ENGINES_REMASTER_ASSETPACK_H

#include "common/array.h"
#include "common/fs.h"
#include "common/hashmap.h"
#include "common/hash-str.h"
#include "common/str.h"
#include "common/stream.h"
#include "graphics/surface.h"

namespace Remaster {

/** 16:9 data of a scene (remaster/gfx/bg/<scene>.wide.json) */
struct WideInfo {
	int left = 0, right = 0;		///< pixels added on each side, at the original scale
	bool clampCamera = false;		///< scrolling scene: show more of the existing background
	bool pillarbox = false;			///< keep 4:3, black bars
	bool hasImage = false;			///< <scene>.wide.png (or its localized version) exists
};

struct SpriteEntry {
	uint16 palette;
	uint16 w, h;
	bool freeform = false;		///< gfx/spr/freeform.tsv: the picture has its own outline
	bool roomLight = false;		///< gfx/spr/roomlight.tsv: lit by the palette of the scene
	/**
	 * gfx/spr/fluid.tsv: this frame is one pose of a movement that repeats, and the pack has the poses
	 * in between: gfx/spr/fluid/<name>-<nn>.png, count of them for the whole turn, as big as the frame
	 */
	int16 fluid = -1;			///< which movement (AssetPack::fluid), -1: none
	float phase = 0;			///< where in the turn this frame is, 0..1
};

/** a movement with more poses than the original frames */
struct FluidMove {
	Common::String name;
	int count = 0;				///< pictures for the whole turn
	Common::Array<float> phases;	///< of the original frames, in increasing order
	/** how far the turn goes from a pose of the original to the next one */
	float step(float phase) const;
};

/**
 * Read-only access to the remaster pack of the running game:
 * <game path>/remaster/.
 * See references/asset-contract.md of Remaster Studio.
 */
class AssetPack {
public:
	AssetPack();
	~AssetPack();

	/** Look for the pack in the game folder (ConfMan "path"). */
	bool open();
	bool isOpen() const { return _open; }
	int scale() const { return _scale; }
	const Common::String &gameId() const { return _gameId; }

	/** Stream of a file inside the pack, relative path with '/' */
	Common::SeekableReadStream *openFile(const Common::String &relPath) const;
	bool exists(const Common::String &relPath) const;

	/**
	 * Image without extension (tries .png then .jpg), converted to ARGB8888 (A in the high byte).
	 * Caller owns the surface. nullptr when missing or unreadable.
	 */
	Graphics::Surface *loadImage(const Common::String &relPathNoExt) const;

	/** Language of the localized backgrounds (painted texts translated), empty for none */
	void setLanguage(const Common::String &lang) { _lang = lang; }
	/**
	 * Background picture of a scene without extension: gfx/bg/<scene>.<lang>[.wide]
	 * when present, else gfx/bg/<scene>[.wide]; empty when there is none.
	 */
	Common::String backgroundPath(const Common::String &scene, bool wide = false) const;

	/** HD background of a scene; 'scale' receives the integer factor of the picture. */
	Graphics::Surface *loadBackground(const Common::String &scene, int origW, int origH, int &scale) const;
	WideInfo wideInfo(const Common::String &scene) const;
	Graphics::Surface *loadWideBackground(const Common::String &scene) const;
	/** <scene>.wide.turn: for every pixel of the wide picture, at the size of the original, the colour of the palette it moves with (0: none) */
	bool loadTurn(const Common::String &scene, uint size, Common::Array<byte> &turn) const;

	/** Sprite index (RSPR) */
	bool hasSprite(uint32 key) const { return _sprites.contains(key); }
	const SpriteEntry *sprite(uint32 key) const;
	const byte *spritePalette(uint16 index) const;
	const FluidMove &fluid(int index) const { return _fluid[index]; }
	int spriteScale() const { return _spriteScale; }

	/** Corrected / translated text for a language ("it", "en"...), UTF-8 */
	bool loadTexts(const Common::String &lang);
	bool text(uint32 key, Common::String &utf8) const;

	/** Recorded voice for a text key: path relative to the pack, empty if none */
	Common::String voicePath(uint32 key, const Common::String &lang) const;
	/**
	 * Recorded piece of music (music/<name>.ogg, name in lower case), empty if none. The part to repeat
	 * comes from music/loops.tsv (name, first and last millisecond); 0, 0: the whole piece
	 */
	Common::String musicPath(const Common::String &name, uint32 &loopStart, uint32 &loopEnd) const;

private:
	bool _open;
	int _scale;
	int _spriteScale;
	Common::String _gameId;
	Common::String _lang;
	Common::FSNode _root;
	Common::HashMap<uint32, SpriteEntry> _sprites;
	Common::Array<byte> _spritePalettes;
	Common::Array<FluidMove> _fluid;
	Common::HashMap<uint32, Common::String> _texts;

	Common::FSNode node(const Common::String &relPath) const;
	bool hasImage(const Common::String &relPathNoExt) const;
	Common::String audioPath(const Common::String &base) const;
	void loadManifest();
	void loadSpriteIndex();
	void loadFluid();
	void loadSpriteFlags(const Common::String &file, bool SpriteEntry::*flag);
};

} // End of namespace Remaster

#endif
