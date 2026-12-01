#!/bin/sh
# Regenerate the sound kit with earshot (https://github.com/Leonxlnx/earshot), then store it as FLAC.
#   pip install "earshot @ git+https://github.com/Leonxlnx/earshot"
cd "$(dirname "$0")" && mkdir -p sfx
while IFS='|' read n q; do earshot make "$q" -o "sfx/$n.wav" && ffmpeg -v error -y -i "sfx/$n.wav" -c:a flac "sfx/$n.flac" && rm "sfx/$n.wav"; done <<'LIST'
whoosh|a fast clean whoosh for a motion graphics transition
whoosh2|soft whoosh pass
swish|a short soft swish for text sliding in
pop|a soft bubbly ui pop
tick|a tiny crisp ui tick
key|a single soft keyboard key press
typing|fast typing on a laptop keyboard
riser|a short tension riser building up
impact|a deep cinematic impact hit with sub
success|a bright pleasant success chime
glitch|a short digital glitch
shimmer|a soft magical shimmer sparkle
lock|a satisfying click lock confirm sound
downlifter|a soft downlifter sweep
blip|a short marimba blip
bed|an upbeat light electronic music loop for a tech product video
LIST
