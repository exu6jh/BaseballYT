# BaseballYT
**BaseballYT** is a catalog of regular-season Major League Baseball game video/audio posted to Youtube, for the purpose of centralized categorization and media preservation. Uploads are taken from a predefined list of sources, and while daily reports are (to be) created for recent uploads, all media in the final list is manually vetted. The main focus is media of full game segments rather than clips.

Vetted videos can be found at [all_videos.csv](all_videos.csv). Entries are formatted as `retro_id,video_uploader,video_title,video_id`.
1. `retro_id` is the Retrosheet ID of the game, `XYZyyyymmddg` where `XYZ` is the three-letter Retrosheet abbreviation of the team, `yyyy` is the year, `mm` is the month, `dd` is the day, and `g` is the game (`0` if the only game of the day, `1` or `2` if a doubleheader.)
2. `video_uploader` is the abbreviated identifier of the uploader as specified in [sources.csv](sources.csv).
3. `video_title` is the title of the video.
4. `video_id` is the Youtube ID of the video as found in the URL (`youtube.com/watch?v=[video_id]`).

Postseason and All-Star Games are purposefully excluded both for ease of parsing, and because they are easy to search directly.

## Timeframe
The original purpose of this project was to locate videos for games in Retrosheet that were or are missing data. The vast majority of said missing data (missing fielding data, pitch data, etc.) occurs prior to 2000, and so only videos for that timeframe are available right now.

I am in the process of adding video from 2000 onwards, although in general games prior to 2000 will be the most strongly vetted.

## Disclaimer
Games are identified from titles through keyword searching, and some games may be missed.

Also, note that channels listed as sources oftentimes have content other than baseball. While I thank the creators of these channels for preserving baseball content, their channels' inclusion within this project is not meant to be an endorsement of any of their other content posted.