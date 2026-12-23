; Copyright (C) 2026.  FCSONG1 - 2A03 playback engine.
; Four streams: pulse1 lead (with vibrato), pulse2 chorus, triangle bass, noise drums.
.segment "CODE"

sound_init:
  lda #$0F
  sta $4015
  lda #$08
  sta $4001
  sta $4005
  lda #$FF
  sta $4008
  lda #$30
  sta $4000
  sta $4004
  sta $400C
  rts

music_start:                     ; start the (single) song from the top
  lda #1
  sta mus_on
  lda #<mel_stream
  sta mp0
  lda #>mel_stream
  sta mp0+1
  lda #<harm_stream
  sta mp1
  lda #>harm_stream
  sta mp1+1
  lda #<bass_stream
  sta mp2
  lda #>bass_stream
  sta mp2+1
  lda #<drum_stream
  sta mp3
  lda #>drum_stream
  sta mp3+1
  lda #0
  sta md0
  sta md1
  sta md2
  sta md3
  sta mnote
  sta mbeat
  sta stepcnt
  sta vibphase
  rts

sound_stop:
  lda #0
  sta mus_on
  lda #$30
  sta $4000
  sta $4004
  lda #$00
  sta $4008
  sta $400C
  rts

; ------------------------------------------------------------------ per frame
sound_tick:
  lda mus_on
  bne :+
  rts
: jsr tick_mel
  jsr tick_harm
  jsr tick_bass
  jsr tick_drum
  inc stepcnt
  lda stepcnt
  cmp #STEP_FRAMES
  bcc :+
  lda #0
  sta stepcnt
  inc mbeat
: rts

; --- lead: pulse 1, constant volume, vibrato ---------------------------------
tick_mel:
  lda md0
  bne @run
@fetch:
  ldy #0
  lda (mp0),y
  beq @end
  cmp #$FF
  bne :+
  lda #<mel_stream
  sta mp0
  lda #>mel_stream
  sta mp0+1
  jmp @fetch
: sta md0
  iny
  lda (mp0),y
  sta tmpn
  ; advance pointer by 4
  lda mp0
  clc
  adc #4
  sta mp0
  bcc @w
  inc mp0+1
@w:
  lda tmpn
  cmp #$FF
  beq @rest
  sta mnote
  tax
  lda per_lo-1,x
  sec
  sbc #2
  sta cp0lo
  lda per_hi-1,x
  sbc #0
  sta cp0hi
  lda #$BA
  sta $4000
  jmp @run
@rest:
  lda #0
  sta mnote
  lda #$30
  sta $4000
@run:
  dec md0
  ; vibrato ~7 Hz
  lda vibphase
  inc vibphase
  and #7
  tax
  lda vibtab,x
  clc
  adc cp0lo
  sta $4002
  bcc :+
  lda cp0hi
  adc #0
  sta $4003
  rts
: lda cp0hi
  sta $4003
  rts
@end:
  jmp sound_stop

; --- chorus: pulse 2, a hair flat and quieter --------------------------------
tick_harm:
  lda md1
  bne @run
@fetch:
  ldy #0
  lda (mp1),y
  beq @end
  cmp #$FF
  bne :+
  lda #<harm_stream
  sta mp1
  lda #>harm_stream
  sta mp1+1
  jmp @fetch
: sta md1
  iny
  lda (mp1),y
  sta tmpn
  lda mp1
  clc
  adc #4
  sta mp1
  bcc :+
  inc mp1+1
: lda tmpn
  cmp #$FF
  beq @rest
  tax
  lda per_lo-1,x
  clc
  adc #1                    ; detune +1 -> slow chorus beating
  sta $4006
  lda per_hi-1,x
  adc #0
  sta $4007
  lda #$B7
  sta $4004
  jmp @run
@rest:
  lda #$30
  sta $4004
@run:
  dec md1
  rts
@end:
  jmp sound_stop

; --- bass: triangle ----------------------------------------------------------
tick_bass:
  lda md2
  bne @run
@fetch:
  ldy #0
  lda (mp2),y
  beq @end
  cmp #$FF
  bne :+
  lda #<bass_stream
  sta mp2
  lda #>bass_stream
  sta mp2+1
  jmp @fetch
: sta md2
  iny
  lda (mp2),y
  sta tmpn
  lda mp2
  clc
  adc #4
  sta mp2
  bcc :+
  inc mp2+1
: lda tmpn
  cmp #$FF
  beq @rest
  tax
  lda per_lo-1,x
  sta $400A
  lda per_hi-1,x
  sta $400B
  lda #$FF
  sta $4008
  jmp @run
@rest:
  lda #$00
  sta $4008
@run:
  dec md2
  rts
@end:
  jmp sound_stop

; --- drums: noise ------------------------------------------------------------
tick_drum:
  lda md3
  bne @run
@fetch:
  ldy #0
  lda (mp3),y
  beq @end
  cmp #$FF
  bne :+
  lda #<drum_stream
  sta mp3
  lda #>drum_stream
  sta mp3+1
  jmp @fetch
: sta md3
  iny
  lda (mp3),y
  sta tmpn
  lda mp3
  clc
  adc #4
  sta mp3
  bcc :+
  inc mp3+1
: lda tmpn
  beq @run
  cmp #1
  bne :+
  lda #$28                  ; kick
  sta $400C
  lda #$0C
  sta $400E
  lda #$08
  sta $400F
  jmp @run
: cmp #2
  bne :+
  lda #$28                  ; snare
  sta $400C
  lda #$05
  sta $400E
  lda #$08
  sta $400F
  jmp @run
: cmp #3
  bne :+
  lda #$24                  ; hat
  sta $400C
  lda #$02
  sta $400E
  lda #$06
  sta $400F
  jmp @run
: lda #$28                  ; open hat / tom
  sta $400C
  lda #$03
  sta $400E
  lda #$0A
  sta $400F
@run:
  dec md3
  rts
@end:
  jmp sound_stop

vibtab: .byte 0,1,2,3,2,1,0,1
