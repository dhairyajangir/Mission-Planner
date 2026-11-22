require_marker log 'LEAVE: MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:Activate' 70 no-activation-return
echo "$(stamp) completed activation before matched observations"
observe_pane() {
    local phase="$1" title xid
    if xdotool search --onlyvisible --name '^Foreground expose control$' >/dev/null 2>&1; then
        finish "foreground control still mapped at $phase"
        exit 0
    fi
    echo "$(stamp) begin uncovered $phase"
    snapshot "$phase"
    xwd -silent -root -out "/evidence/root-$phase.xwd"
    for symbol in id registration; do
        case "$symbol" in id) title='^Flight Identification:$';; registration) title='^Aircraft Registration$';; esac
        xid=$(xdotool search --onlyvisible --name "$title" | head -1 || true)
        if [[ -n "$xid" ]]; then
            xwininfo -id "$xid" > "/evidence/geometry-$symbol-$phase.txt"
            timeout 3 xwd -silent -id "$xid" -out "/evidence/client-$symbol-$phase.xwd" || echo "client image unavailable $symbol $phase"
        fi
    done
    echo "$(stamp) end uncovered $phase"
}
sleep 2
observe_pane untouched-start
sleep 12
observe_pane before
xmessage -title 'Foreground expose control' -geometry 1278x798+0+0 -background '#52b99a' 'Local display control' >/evidence/cover.log 2>&1 &
cover_pid=$!
require_marker window '^Foreground expose control$' 15 no-cover
cover=$(xdotool search --onlyvisible --name '^Foreground expose control$' | head -1)
xdotool windowraise "$cover"
sleep 2
echo "$(stamp) cover visible $cover"
xwininfo -root -tree >/evidence/windows-covered.txt
xwininfo -id "$cover" >/evidence/geometry-cover.txt
# Record selected raw root pixel words from the continuously mapped Xvfb framebuffer.
# Keep the covered display out of the application screenshot sequence.
python3 - <<'PY'
import struct
from pathlib import Path
raw=Path('/tmp/framebuffer/Xvfb_screen0').read_bytes()
h=struct.unpack('>25I',raw[:100])
size,version,fmt,depth,w,height,xoff,order,unit,bitorder,pad,bpp,stride,vis,r,g,b,bpr,entries,ncolors,*rest=h
assert version==7 and fmt==2 and bpp==32 and (w,height)==(1280,800)
base=size+ncolors*12
out=['x\ty\trgb']
for x,y in [(100,110),(350,180),(700,260),(1140,620),(1230,720)]:
    k=base+y*stride+x*4
    word=int.from_bytes(raw[k:k+4],'little' if order==0 else 'big')
    def channel(mask): return (word & mask)//(mask & -mask)
    out.append('%d\t%d\t%02x%02x%02x'%(x,y,channel(r),channel(g),channel(b)))
Path('/evidence/covered-pixels.tsv').write_text('\n'.join(out)+'\n')
PY
sleep 2
echo "$(stamp) dismissing only local cover process $cover_pid"
kill "$cover_pid"
wait "$cover_pid" || true
for n in {1..30}; do
    if ! xdotool search --onlyvisible --name '^Foreground expose control$' >/dev/null 2>&1; then break; fi
    sleep 0.1
done
observe_pane after
sleep 12
observe_pane after-12
sleep 30
observe_pane after-42
finish 'matched expose observation complete'
