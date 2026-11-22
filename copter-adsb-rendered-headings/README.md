# Two missing headings on the rendered stock ADS-B page

In three ordinary Mission Planner 1.3.83 Linux/Mono captures, the ADS-B settings page appeared and both parameter descriptions were visible. The headings `ADSB Type (ADSB_TYPE)` and `Enable Avoidance using ADSB (AVD_ENABLE)` remained blank. Each named heading occupied 829 × 16 pixels in the X window tree. Every one of its 13,264 screen pixels had the page background color, RGB (38, 39, 40). [Rendered screen](../gui-original-copter-adsb-thread-samples/long-window/screen-adsb-90.png) · [Named heading and description windows](../gui-original-copter-adsb-thread-samples/long-window/windows-adsb-90.txt#L89)

| Region | Non-background pixels before the page appeared | Non-background pixels on the rendered page |
| --- | ---: | ---: |
| Hardware heading | 0 | 0 |
| Hardware description immediately below it | 0 | 4,765 |
| Avoidance heading | 0 | 0 |
| Avoidance description immediately below it | 0 | 1,166 |

The measurements matched on the 90-second capture, both pre-cover captures from the exposure study, and the completed exposure study's last post-cover capture. An earlier capture in each run showed a uniformly blank pane. The direct Xvfb framebuffer and the X-root image agreed byte for byte in all four regions at each observation. These read paths observe the same display. [First pre-cover screen](../gui-original-copter-adsb-expose-comparison/screen-before.png) · [Second pre-cover screen](../gui-original-copter-adsb-expose-comparison/comparison/screen-before.png) · [Final post-cover screen](../gui-original-copter-adsb-expose-comparison/comparison/screen-after-42.png)

The standalone Mono study had already measured blank headings. These captures establish the same omission in the original running application. The time of the first pane paint between captures, the cause of the missing text, and native Windows behavior remain unresolved. [Standalone comparison](../copter-adsb-mono-page-paint/README.md) · [Existing paint timeline](../copter-adsb-first-paint/README.md)

Run `python -B copter-adsb-rendered-headings/verify.py` from the repository root with Pillow installed. The [verifier](verify.py) gets each control rectangle from the corresponding captured window tree and compares its pixels in both archived images.
