# Screen videos

`start_recording` / `stop_recording` make videos to be watched, not endured:

- While recording, the mouse glides to each target and pauses 0.7 s before and after the action.
- `stop_recording` cuts duplicate still frames (`mpdecimate`). Pauses play 3× faster, motion stays real-time, a short toast stays visible.
- The video is H.264 MP4, at most 1280 px wide, `faststart`. It plays inline in Jira, Slack and GitHub.
- A contact sheet (up to 8×8 tiles) lets the agent check that every step is in the video.

The encoding needs [ffmpeg](https://ffmpeg.org): `brew install ffmpeg`. Without it you get the raw `.mov`.
