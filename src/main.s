; Copyright (C) 2026.  FCSONG1 - "Miku sings Romeo to Cinderella"
; NROM-256 (mapper 0): 32K PRG, 8K CHR, no mapper, 2A03 only.
; The singer is a layered sprite model: body + eyes + mouth are independent
; tile sets the engine swaps and slides every frame (a Live2D-style rig).
.macpack longbranch

BTN_A      = $80
BTN_B      = $40
BTN_SEL    = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

GX = 132                 ; singer base x
GY = 158                 ; singer base y

.segment "HEADER"
  .byte $4E,$45,$53,$1A, 2, 1, $00, $00     ; "NES", 32K PRG, 8K CHR, mapper 0

.segment "CHARS"
  .incbin "chr.bin"

.segment "RODATA"
  .include "song.inc"

.segment "ZEROPAGE"
frame:     .res 1
nmi_ready: .res 1
ppumask_v: .res 1
ppuctrl_v: .res 1
ptr:       .res 2
oapp:      .res 2
tmp:       .res 4
pad:       .res 1
padprev:   .res 1
padnew:    .res 1
oam_i:     .res 1
m_ox:      .res 1
m_oy:      .res 1
paused:    .res 1
vlen:      .res 1
; animation
ex:        .res 1
mo:        .res 1
bob:       .res 1
sway:      .res 1
bar:       .res 1
lyrix:     .res 1
mexpr:     .res 1
mtimer:    .res 1
tmpb:      .res 1
tmpn:      .res 1
ncnt:      .res 1
tmpy:      .res 1
; sound
mus_on:    .res 1
stepcnt:   .res 1
mbeat:     .res 1
mnote:     .res 1
vibphase:  .res 1
mp0:       .res 2
mp1:       .res 2
mp2:       .res 2
mp3:       .res 2
md0:       .res 1
md1:       .res 1
md2:       .res 1
md3:       .res 1
cp0lo:     .res 1
cp0hi:     .res 1

.segment "BSS"
vbuf:      .res 160
nx:        .res 6
ny:        .res 6
nt:        .res 6

.segment "CODE"
reset:
  sei
  cld
  ldx #$40
  stx $4017
  ldx #$FF
  txs
  inx
  stx $2000
  stx $2001
  stx $4010
  bit $2002
: bit $2002
  bpl :-
  lda #0
  ldx #0
: sta $0000,x
  sta $0100,x
  sta $0200,x
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
  inx
  bne :-
: bit $2002
  bpl :-
  jsr load_pal
  lda #<nt_stage
  sta ptr
  lda #>nt_stage
  sta ptr+1
  jsr load_nt
  jsr sound_init
  jsr music_start
  jsr init_notes
  jsr oam_clear
  lda #0
  sta $2003
  lda #$02
  sta $4014
  lda #$90                  ; NMI on, background pattern table at $1000
  sta ppuctrl_v
  lda #%00011110
  sta ppumask_v
  sta $2001
  lda ppuctrl_v
  sta $2000
  jmp main_loop

; ------------------------------------------------------------------ nmi / irq
nmi:
  pha
  txa
  pha
  tya
  pha
  lda nmi_ready
  beq @audio
  lda #0
  sta $2003
  lda #$02
  sta $4014
  ldx #0
@blk:
  lda vbuf,x
  beq @flushed
  bit $2002
  sta $2006
  lda vbuf+1,x
  sta $2006
  ldy vbuf+2,x
  inx
  inx
  inx
@byte:
  lda vbuf,x
  sta $2007
  inx
  dey
  bne @byte
  beq @blk
@flushed:
  lda #0
  sta vbuf
  bit $2002
  lda ppuctrl_v
  sta $2000
  lda #0
  sta $2005
  sta $2005
  lda ppumask_v
  sta $2001
  lda #0
  sta nmi_ready
@audio:
  inc frame
  lda paused
  bne @nomus
  jsr sound_tick
@nomus:
  pla
  tay
  pla
  tax
  pla
irq:
  rti

; ------------------------------------------------------------------ main loop
main_loop:
: lda nmi_ready
  bne :-
  jsr read_pad
  lda #0
  sta vlen
  sta vbuf
  lda padnew
  and #BTN_START
  beq :+
  lda paused
  eor #1
  sta paused
:   lda padnew
  and #BTN_A
  beq :++
  inc mexpr
  lda mexpr
  cmp #6
  bcc :+
  lda #0
  sta mexpr
: lda #90
  sta mtimer
: lda paused
  beq @play
  jsr build_sprites
  jmp @end
@play:
  jsr anim_update
  jsr stage_fx
  jsr build_sprites
@end:
  lda #1
  sta nmi_ready
  jmp main_loop

; ------------------------------------------------------------------ helpers
read_pad:
  lda pad
  sta padprev
  lda #1
  sta $4016
  lsr
  sta $4016
  ldx #8
: lda $4016
  and #3
  cmp #1
  rol pad
  dex
  bne :-
  lda padprev
  eor #$FF
  and pad
  sta padnew
  rts

oam_clear:
  lda #$F8
  ldx #0
: sta $0200,x
  inx
  inx
  inx
  inx
  bne :-
  rts

; A = hi, Y = lo, tmp = length, data at (ptr)
vpush:
  ldx vlen
  sta vbuf,x
  tya
  sta vbuf+1,x
  lda tmp
  sta vbuf+2,x
  ldy #0
: lda (ptr),y
  sta vbuf+3,x
  inx
  iny
  cpy tmp
  bne :-
  inx
  inx
  inx
  stx vlen
  lda #0
  sta vbuf,x
  rts

load_nt:                    ; (ptr) -> $2000, 1024 bytes (nametable + attributes)
  bit $2002
  lda #$20
  sta $2006
  lda #0
  sta $2006
  ldx #4
  ldy #0
: lda (ptr),y
  sta $2007
  iny
  bne :-
  inc ptr+1
  dex
  bne :-
  rts

load_pal:
  bit $2002
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda pal_bg,x
  sta $2007
  inx
  cpx #16
  bne :-
  ldx #0
: lda pal_spr,x
  sta $2007
  inx
  cpx #16
  bne :-
  rts

; draw a meta list at (ptr) into OAM starting at byte X, offset by m_ox/m_oy
draw_meta:
  ldy #0
@lp:
  lda (ptr),y
  cmp #$80
  beq @done
  clc
  adc m_oy
  sta $0200,x
  iny
  lda (ptr),y
  sta $0201,x
  iny
  lda (ptr),y
  sta $0202,x
  iny
  lda (ptr),y
  clc
  adc m_ox
  sta $0203,x
  iny
  inx
  inx
  inx
  inx
  jmp @lp
@done:
  stx oam_i
  rts

set_base:
  lda #GX
  clc
  adc sway
  sta m_ox
  lda #GY
  clc
  adc bob
  sec
  sbc #1
  sta m_oy
  rts

; ------------------------------------------------------------------ animation
anim_update:
  lda mbeat
  lsr
  lsr
  lsr
  lsr
  sta bar
@mod:
  lda bar
  cmp #34
  bcc @ok
  sec
  sbc #34
  sta bar
  jmp @mod
@ok:
  lda bar
  tax
  lda exptab,x
  sta ex
  lda frame                 ; blink every ~2 s
  and #$7F
  cmp #4
  bcs :+
  lda #3
  sta ex
:
  lda mtimer
  beq @noman
  dec mtimer
  lda mexpr
  sta ex
@noman:
  lda mnote
  beq @shut
  lda frame
  lsr
  lsr
  and #7
  tax
  lda mouthseq,x
  sta mo
  jmp @bob
@shut:
  lda #0
  sta mo
@bob:
  lda frame
  lsr
  lsr
  and #31
  tax
  lda bobtab,x
  sta bob
  lda frame
  lsr
  lsr
  lsr
  clc
  adc #8
  and #31
  tax
  lda swaytab,x
  sta sway
  jsr update_lyric
  rts

update_lyric:
  lda bar
  lsr
  lsr
  lsr
  sta tmpb
@m:
  lda tmpb
  cmp #6
  bcc @ok
  sec
  sbc #6
  sta tmpb
  jmp @m
@ok:
  lda tmpb
  cmp lyrix
  beq @done
  sta lyrix
  asl
  tax
  lda lyric_tbl,x
  sta ptr
  lda lyric_tbl+1,x
  sta ptr+1
  lda #26
  sta tmp
  lda #$23
  ldy #$83                  ; row 28, column 3
  jsr vpush
@done:
  rts

stage_fx:                   ; pulse the spotlight colour every 8 frames
  lda frame
  and #7
  bne @done
  lda frame
  lsr
  lsr
  lsr
  and #3
  asl
  asl
  clc
  adc #<pal_anim
  sta ptr
  lda #>pal_anim
  adc #0
  sta ptr+1
  lda #4
  sta tmp
  lda #$3F
  ldy #$06
  jsr vpush
@done:
  rts

; ------------------------------------------------------------------ sprite build
build_sprites:
  lda #0
  sta oam_i
  sta m_ox                  ; face sprites carry absolute screen coords
  lda #$FF
  sta m_oy                  ; OAM y is screen y - 1
  lda ex
  asl
  tax
  lda eyes_tbl,x
  sta ptr
  lda eyes_tbl+1,x
  sta ptr+1
  ldx oam_i
  jsr draw_meta
  lda mo
  asl
  tax
  lda mouth_tbl,x
  sta ptr
  lda mouth_tbl+1,x
  sta ptr+1
  ldx oam_i
  jsr draw_meta
  jsr draw_notes
  jsr hide_rest
  rts

; hide any OAM entries not written this frame (full 256-byte DMA would show them)
hide_rest:
  ldx oam_i
  lda #$F0
@fill:
  sta $0200,x
  inx
  bne @fill
  rts

draw_notes:
  lda #$00
  sta oapp
  lda #$02
  sta oapp+1
  ldx #0
@each:
  stx ncnt
  lda ny,x
  sec
  sbc #1
  cmp #60
  bcs @keep
  lda #200
  sta ny,x
  lda nt,x
  clc
  adc #1
  and #3
  sta nt,x
@keep:
  sta ny,x
  lda ncnt
  asl
  asl
  clc
  adc oam_i
  tay
  lda ny,x
  sec
  sbc #1
  sta (oapp),y
  iny
  ldx ncnt
  lda nt,x
  tax
  lda note_tiles,x
  sta (oapp),y
  iny
  lda #2
  sta (oapp),y
  iny
  ldx ncnt
  lda ncol,x
  sta (oapp),y
  ldx ncnt
  inx
  cpx #6
  bcc @each
  lda oam_i
  clc
  adc #24
  sta oam_i
  rts

init_notes:
  ldx #5
: lda nyseed,x
  sta ny,x
  lda #0
  sta nt,x
  dex
  bpl :-
  rts

.segment "RODATA"
exptab:   .byte 0,0
          .byte 0,0,1,0,4,0,1,0
          .byte 4,1,2,1,4,1,2,4
          .byte 0,0,1,0,4,0,1,0
          .byte 4,1,2,1,4,1,2,4
mouthseq: .byte 2,3,4,3,1,3,4,2
bobtab:   .byte 0,0,1,1,1,2,2,2,2,2,1,1,1,0,0,0
          .byte 0,0,$FF,$FF,$FF,$FE,$FE,$FE,$FE,$FE,$FF,$FF,$FF,0,0,0
swaytab:  .byte 0,0,0,1,1,1,0,0,0,0,0,$FF,$FF,$FF,0,0
          .byte 0,0,0,1,1,1,0,0,0,0,0,$FF,$FF,$FF,0,0
ncol:     .byte 48,80,200,216,64,192
nyseed:   .byte 200,150,110,230,90,170
eyes_tbl: .word eyes0,eyes1,eyes2,eyes3,eyes4,eyes5
mouth_tbl:.word mouth0,mouth1,mouth2,mouth3,mouth4,mouth5
lyric_tbl:.word lyric0,lyric1,lyric2,lyric3,lyric4,lyric5

.segment "RODATA"
  .include "data.inc"

.segment "CODE"
  .include "sound.s"

.segment "VECTORS"
  .word nmi, reset, irq
