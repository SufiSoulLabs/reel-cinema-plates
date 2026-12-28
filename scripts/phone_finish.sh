#!/usr/bin/env bash
# Finish a clip for phones: 1080x1920, a faint wet-air glow (2%: at 6% it veiled dark faces in grey), faint red halation round small bright lights only (never over a bright sky, snow or sand), no grain (it does not survive upload).
# Usage: bash scripts/phone_finish.sh in.mp4 out.mp4      Cuts the clip in four and works on all parts at once. Needs FFmpeg with zscale.
set -euo pipefail
in=$1; out=$2; d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
n=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$in" | tr -dc 0-9); step=$(( (n + 3) / 4 )); jobs=()
tag="color_primaries=bt709:color_trc=bt709:colorspace=bt709"
for k in 0 1 2 3; do
  a=$((k * step)); [ "$a" -lt "$n" ] || continue
  ffmpeg -y -v error -i "$in" -an -filter_complex "[0:v]trim=start_frame=$a:end_frame=$((a + step)),setpts=PTS-STARTPTS,setparams=range=tv:$tag,zscale=w=1080:h=1920:f=lanczos:t=linear:m=gbr:r=pc:npl=100,format=gbrp16le,split=3[a][b][c];[b]curves=all='0/0 0.45/0 0.8/1 1/1',split[p][q];[q]gblur=sigma=90[wide];[p][wide]blend=all_expr='max(0,A-1.6*B)',gblur=sigma=7,colorchannelmixer=rr=0.10:gg=0.03:bb=0[h];[c]gblur=sigma=40[m];[a][m]blend=all_mode=normal:all_opacity=0.98[am];[am][h]blend=all_mode=addition,setparams=range=pc:color_primaries=bt709:color_trc=linear:colorspace=gbr,zscale=t=bt709:m=bt709:p=bt709:r=tv,format=yuv420p[o]" \
    -map "[o]" -c:v libx264 -preset medium -crf 15 -maxrate 20M -bufsize 20M -g 12 -bf 2 -flags +cgop -color_primaries bt709 -color_trc bt709 -colorspace bt709 "$d/$k.mp4" & jobs+=($!)
  echo "file '$d/$k.mp4'" >> "$d/list"
done
for j in "${jobs[@]}"; do wait "$j"; done
ffmpeg -y -v error -f concat -safe 0 -i "$d/list" -i "$in" -map 0:v -map "1:a?" -c:v copy -c:a aac -b:a 160k -movflags +faststart "$out"
