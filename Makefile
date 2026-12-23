ROM = fcsong1.nes

all: $(ROM)

build/chr.bin build/data.inc: tools/art.py
	python3 tools/art.py

build/song.inc: tools/song.py
	python3 tools/song.py

$(ROM): src/main.s src/sound.s src/nes.cfg build/data.inc build/song.inc
	mkdir -p build
	ca65 -g src/main.s -o build/main.o -I src -I build --bin-include-dir build
	ld65 -C src/nes.cfg build/main.o -o $(ROM) -Ln build/labels.txt -m build/map.txt
	cp $(ROM) docs/demo/
	@ls -l $(ROM)

clean:
	rm -rf build $(ROM)

test: $(ROM)
	node tools/test.js
