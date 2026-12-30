# Potree Point Cloud Web Host

Site for sharing point clouds in the browser, using [Potree](https://github.com/potree/potree) and GitHub Pages.

Clouds are stored as [COPC](https://copc.io) (`.copc.laz`): one compressed file per cloud, streamed in pieces as the viewer needs them.

## Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
brew install pdal    # or: conda install -c conda-forge pdal
```

PDAL is only needed to convert clouds, not to preview or host them.

## Add a point cloud

1. Put a `.las` or `.laz` file in `point-clouds/`
2. Convert it:

   ```sh
   python scripts/convert.py
   ```

3. Optionally, edit its `title` in `point-clouds/index.json`. Your titles are kept on later runs
4. Preview at <http://localhost:8000>:

   ```sh
   python -m RangeHTTPServer 8000
   ```

5. Commit and push

Files that are already converted are skipped. To reconvert one, name it: `python scripts/convert.py point-clouds/scan.las`.
To remove a cloud, delete its `.copc.laz` file (and the raw file, or it will be converted again), then rerun the script.

Coordinates are stored to 1 mm.

### Choose which attributes to keep

Standard attributes (position, colour, intensity, classification and so on) are always kept. Extra attributes are dropped to save space unless you name them:

```sh
python scripts/convert.py --list point-clouds/scan.las
python scripts/convert.py --keep "range,Roughness (0.75)" point-clouds/scan.las
```

Use `--keep all` to keep everything. Case and punctuation in names don't matter. The choice isn't remembered, so repeat `--keep` when reconverting.

## Colour by an attribute

In the viewer, open the sidebar, go to **Scene** and click the cloud. Under its properties, pick an **Attribute**, then drag the range slider to set which values the gradient covers. Viridis is the default gradient; others are listed below the slider. Points with no value are grey.

## Publish

1. Push this repository to GitHub
2. Go to **Settings → Pages**, choose **Deploy from a branch**, then select `main` and `/ (root)`

The site appears at `https://<user>.github.io/<repo>/`. Link to a single cloud with `viewer.html?cloud=<file name without .copc.laz>`.

## Limits

- GitHub rejects files over 100 MB.
- GitHub Pages sites can be up to 1 GB.
- Git LFS does not work with GitHub Pages.
- On most plans, Pages needs a public repository. The published site is normally public either way.

## Layout

```
index.html        list of point clouds
viewer.html       Potree viewer
point-clouds/     converted clouds and index.json
scripts/          conversion script
lib/              Potree 1.8.2 and its dependencies, trimmed to what the viewer uses
```

Potree has small local changes that load extra attributes from COPC files. They are marked `LOCAL PATCH` in `lib/potree/potree.js` and `lib/potree/workers/EptLaszipDecoderWorker.js`, and must be reapplied if you upgrade Potree.
