import csv, re, time
import yt_dlp
from identifiers import teamdict, ignore, special_games
from pathlib import Path

extract_videos = {
    "extract_flat": True,
    "skip_download": True,
    "quiet": True
}

months = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12
}

def process_title(title):
    f_title = " ".replace("/", " ").replace("-", " ").join(title.split())

    date = [-1, -1, -1]
    if raw_date_search := re.search(r"\d\d\d\d[\/\- ]\d\d?[\/\- ]\d\d?", f_title):
        raw_date = raw_date_search.group()
        date_nums = re.split(r"[\/\- ]", raw_date)
        year = int(date_nums[0])
        date[0], date[1], date[2] = year, int(date_nums[1]), int(date_nums[2])
    elif raw_date_search := re.search(r"\d\d?[\/\- ]\d\d?[\/\- ]\d\d\d?\d?", f_title):
        raw_date = raw_date_search.group()
        date_nums = re.split(r"[\/\- ]", raw_date)
        year = int(date_nums[2])
        if year < 30:
            year += 2000
        elif year < 100:
            year += 1900
        date[0], date[1], date[2] = year, int(date_nums[0]), int(date_nums[1])
    else:
        if raw_year_search := re.search(r"\d\d\d\d", f_title):
            date[0] = int(raw_year_search.group())
        if raw_md_search := re.search(fr"({"|".join(months)})[^\- ]*[\- ]\d\d?", f_title):
            raw_md = raw_md_search.group()
            md_nums = re.split(r"[\- ]", raw_md)
            date[1], date[2] = int(months[md_nums[0][:3]]), int(md_nums[1])
        elif raw_md_search := re.search(r"\d\d?[\/\- ]\d\d?", f_title):
            raw_md = raw_md_search.group()
            md_nums = re.split(r"[\/\- ]", raw_md)
            date[1], date[2] = int(md_nums[0]), int(md_nums[1])

    teams = set()
    for team in teamdict:
        if team.lower() in f_title.lower():
            for retroteam in teamdict[team]:
                teams.add(retroteam)

    return date, teams

def seconds_to_timestamp(duration):
    minutes, s = divmod(duration, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def find_candidates(gamedict, date, teams, title):
    if len(teams) == 0:
        print(f"No MLB teams located in title {title}")
        return []

    num_dates = len([i for i in range(3) if date[i] >= 0])
    if num_dates == 3:
        date_format = f"{date[0]}/{date[1]:02d}/{date[2]:02d}"
        if date[0] in gamedict and date_format in gamedict[date[0]]:
            games_on_day = gamedict[date[0]][date_format]
            teams_on_day = [team for team in teams if team in games_on_day]
            if len(teams_on_day) > 0:
                if len(teams_on_day) == 1:
                    print(f"{title}: only one team listed in title played on {date_format}, {teams_on_day[0]} played {games_on_day[teams_on_day[0]]}")
                    return []
                else:
                    candidates = [team for team in teams_on_day if games_on_day[team] in teams_on_day]
                    if len(candidates) == 0:
                        print(f"{title}: multiple candidates for teams listed in title ({teams_on_day}) played on {date_format}, but none played each other")
                        return []
                    else:
                        return candidates
            else:
                print(f"{title}: no teams in candidate teams {teams} played on date {date_format}")
                return []
        else:
            print(f"{title}: could not find games in Retrosheet on date {date_format}")
            return []
    else:
        if date[0] < 0:
            print(f"{title}: no year detected")
            return []
        else:
            teams = [team for team in teams if team in gamedict[date[0]]]
            print(title, date, teams)
            return []

def main():
    games = {}
    for file in sorted(file for file in (Path(__file__).resolve().parent / "games").iterdir() if not file.is_dir()):
        year = int(file.stem)
        games[year] = games.get(year, {})
        with open(file, newline='', encoding='utf-8') as gamecsv:
            reader = csv.reader(gamecsv)
            for line in reader:
                if not line[0] in games[year]:
                    games[year][line[0]] = {}
                games[year][line[0]][line[1]] = line[2]
                games[year][line[0]][line[2]] = line[1]

                if not line[1] in games[year]:
                    games[year][line[1]] = {}
                games[year][line[1]][line[0]] = line[2]
                games[year][line[1]][line[2]] = line[0]

                if not line[2] in games[year]:
                    games[year][line[2]] = {}
                games[year][line[2]][line[0]] = line[1]
                games[year][line[2]][line[1]] = line[0]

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
                if any([ignore_str.lower() in title.lower() for ignore_str in ignore]) or any([special_game.lower() in title.lower() for special_game in special_games]):
                    continue
                date, teams = process_title(title)

                duration = int(video["duration"])
                timestamp = seconds_to_timestamp(duration)

                if len(teams) < 2 and len([i for i in range(3) if date[i] >= 0]) < 3:
                    print(title, date, teams, timestamp)
                else:
                    candidates = find_candidates(games, date, teams, title)
        print("\nWaiting a few seconds to space out yt-dlp calls.\n")
        time.sleep(5)
    print(f"Finished processing {len(sources)} sources.")

if __name__ == "__main__":
    main()