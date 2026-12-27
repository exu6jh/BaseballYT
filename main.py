import csv, time
import yt_dlp
from yt_dlp.utils import DateRange
from identifiers import ignore, special_games
from parse_title import Schedule, rank_candidates, best_candidate, phrase_matcher, normalize

extract_videos = {
    "extract_flat": True,
    "skip_download": True,
    "quiet": True
}

def seconds_to_timestamp(duration):
    minutes, s = divmod(duration, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def describe(candidate):
    game = candidate.game
    dh = f" (game {game.num})" if game.num else ""
    return f"{game.day:%Y/%m/%d} {game.away} @ {game.home}{dh} [score {candidate.score}]"

def report(title, timestamp, candidates):
    if not candidates:
        print(f"{title} ({timestamp}): no matching games")
    elif best := best_candidate(candidates):
        print(f"{title} ({timestamp}): {describe(best)}")
    else:
        print(f"{title} ({timestamp}): ambiguous, {len(candidates)} candidates")
        for candidate in candidates[:5]:
            print(f"    {describe(candidate)}")

def main():
    schedule = Schedule()
    skip_re = phrase_matcher(ignore + special_games)

    sources = []
    with open('sources.csv', newline='', encoding='utf-8') as sourcecsv:
        reader = csv.reader(sourcecsv)
        for line in reader:
            sources.append(line)
    for source in sources:
        print(f"Processing {source[0]}")
        url = f"https://www.youtube.com/@{source[0]}/videos"
        with yt_dlp.YoutubeDL(extract_videos) as ydl:
            result = ydl.extract_info(url, download=False)
            for video in result["entries"]:
                title = video["title"]
                if skip_re.search(normalize(title)):
                    continue

                duration = int(video["duration"])
                timestamp = seconds_to_timestamp(duration)

                candidates = rank_candidates(title, schedule)
                report(title, timestamp, candidates)
        print("\nWaiting a few seconds to space out yt-dlp calls.\n")
        time.sleep(3)
    print(f"Finished processing {len(sources)} sources.")

if __name__ == "__main__":
    main()
