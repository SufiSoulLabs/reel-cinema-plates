#!/usr/bin/env bash
# Lay small true 3D things (bullets, coins, keys) over a finished film. The pictures come from blender_worker's mode `overlay`.
# Usage: bash scripts/lay_over.sh film.mp4 overlay_frames_dir first_frame out.mp4 [softness 0.7] [brightness 1.0]
# The film is brought to the overlay's size. The things are softened a touch, so they are no sharper than the film. Run scripts/phone_finish.sh afterwards: one glow over both joins them.
set -euo pipefail
film=$1; dir=$2; first=$3; out=$4; soft=${5:-0.7}; gain=${6:-1.0}
size=$(ffprobe -v error -show_entries stream=width,height -of csv=p=0:s=x "$dir/$(printf 'frame_%04d.png' "$first")"); fps=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$film")
have=$(ls "$dir" | grep -c '^frame_.*png$'); need=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$film" | tr -dc 0-9)
[ "$have" -ge "$need" ] || { echo "overlay has $have pictures, the film needs $need" >&2; exit 1; }
ffmpeg -y -v error -i "$film" -framerate "$fps" -start_number "$first" -i "$dir/frame_%04d.png" -filter_complex \
  "[0:v]scale=${size/x/:}:flags=lanczos:in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp,setparams=range=pc[f];[1:v]format=gbrap,premultiply=inplace=1,gblur=sigma=$soft,colorchannelmixer=rr=$gain:gg=$gain:bb=$gain,unpremultiply=inplace=1[o];[f][o]overlay=format=gbrp:shortest=1,setparams=range=pc,scale=in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p[v]" \
  -map "[v]" -map "0:a?" -c:v libx264 -crf 12 -preset medium -c:a copy -colorspace bt709 -color_primaries bt709 -color_trc bt709 "$out"
