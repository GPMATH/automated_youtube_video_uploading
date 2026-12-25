# Why NASA cut the cables on Mars

Review cut only. Never auto-publish. Footage courtesy NASA/JPL-Caltech. Original onboard images of Perseverance, 18 February 2021. Reframed for vertical playback with time compression, slow motion and repeated camera angles. AI-generated narration and recreated effects. No onboard audio, music, NASA title card or mission-control personnel included. No endorsement implied.

## Source and rights review • 25 December 2026

- [Official recording and attribution](https://science.nasa.gov/resource/perseverance-rovers-descent-and-touchdown-on-mars-onboard-camera-views/)
- [NASA SVS file listing](https://science.nasa.gov/svs/perseverance-rovers-descent-and-touchdown-on-mars/)
- [Mission background](https://www.jpl.nasa.gov/images/pia24319-perseverance-touches-down-on-mars-illustration/)
- [NASA media guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [JPL policy](https://www.jpl.nasa.gov/jpl-image-use-policy/)

NASA lists NASA/JPL-Caltech as source. No separate third-party credit identified for the onboard footage. Intended use is factual editorial commentary. Preserve credits, confirm rights for the intended distribution, and keep on hold for commercial approval. Do not use for advertising or imply endorsement. Source checksum in cut.py. Source video is not redistributed in this repository.

## Rebuild in a clean Linux folder
Install Python 3, FFmpeg with libass, and Liberation Sans. Run from episodes/03. The repository audio is Opus compressed so output differs slightly from the original WAV master.

    curl -fL 'https://assets.science.nasa.gov/content/dam/science/cds/svs/a030000/a031200/a031250/Perseverance-landing-1080p.mp4' -o mars.mp4
    for track in sky fx; do base64 -d "$track.ogg.b64" | ffmpeg -i pipe:0 "$track.wav"; done
    python3 finish.py

Use fresh intermediate files after edit changes. No credentials or external publishing.
