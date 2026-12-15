# Deny Everything: The Golden Retriever Sofa Cushion Contest

[![make.fun](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/toirant/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f-repo/rank.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/toirant/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f-repo/reward.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

An editorial cartoon drawn entirely by a standard-library Python program:
a golden retriever sits proudly in the exploded remains of a sofa cushion,
white fluff drifted across the seat, arms and rug, one paw raised in a calm
"wasn't me", half-lidded eyes sliding away from the evidence, and a halo of
cushion stuffing floating over its head. The torn cushion halves flank the
fluff mound, stuffing still escaping along each rip. A crooked picture of
the sofa as it once was hangs on the wall.

## How it works

`main.py` contains a small span-filling rasteriser (ellipses, rounded
rectangles, scanline polygons, thick polylines, Chaikin-smoothed blobs).
The scene is rendered at twice final size for smooth edges, box-downsampled
to 1024x1024, and written as a PNG by hand with `zlib` and `struct`.
No third-party packages, no network, fully deterministic.

## Run

```sh
python3 main.py            # writes /output/entry.png
OUTPUT_DIR=. python3 main.py   # writes ./entry.png
```

Output: one 1024x1024 PNG, well under the 1 MiB cap.

## License

MIT

[Bounty page](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
