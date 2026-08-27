import os
import json
import regex
import uuid


def create_working_set(dst, base_index) -> list[str]:
    working_set = []

    for activity_index in os.listdir(dst):
        if int(activity_index) > base_index:
            activity_uuid = fr"{dst}\{str(uuid.uuid4())}"
            os.rename(os.path.join(dst, activity_index), activity_uuid)
            working_set.append(activity_uuid)

    return working_set


def find_last_saved_activity(dst) -> int:
    saved_activities: list[int] = []

    for activity_index in os.listdir(dst):
        activity_root = fr"{dst}\{activity_index}"
        activity_file = fr"{activity_root}\manifest.json"

        with open(activity_file, encoding="utf-8") as activity:
            data = json.load(activity)

            if len(regex.findall(r"output\/\KRandom", data["payload"][0]["audio_path"])) > 0:
                saved_activities.append(int(activity_index))

    return sorted(saved_activities, key=int)[-1] + 1


def iterate_over_text(dst):
    activity_index = find_last_saved_activity(dst)
    working_set = create_working_set(dst, activity_index)

    for activity_uuid in working_set:
        activity_root = fr"{dst}\{activity_index}"
        os.rename(activity_uuid, activity_root)

        activity_file = fr"{activity_root}\manifest.json"
        with open(activity_file, encoding="utf-8") as activity:
            data = json.load(activity)

            for (i, elem) in enumerate(data["payload"]):
                is_applicable = len(regex.findall(r"output\/\KDiscord|Telegram|DiscordQueue|TelegramBot", data["payload"][i]["audio_path"])) > 0

                if is_applicable:
                    activity_type = dst.split("\\")[-1]
                    data["payload"][i]["audio_path"] = regex.sub(fr"output\/(Discord|Telegram|DiscordQueue|TelegramBot)\/{activity_type}\/\d+",
                                                                 f"output/Random/{activity_type}/{activity_index}",
                                                                 data["payload"][i]["audio_path"])

        json.dump(data, open(activity_file, mode="w", encoding="utf-8"), ensure_ascii=False, indent=4)
        activity_index += 1


def iterate_over_mashups(dst):
    for (idx, dirent) in enumerate(dst):
        print(os.path.abspath(dirent))
        dirnam = os.path.dirname(os.path.abspath(dirent))
        os.rename(os.path.abspath(dirent), f"{idx+1}")

        data = json.load(open(f"{dirnam}\\{idx+1}\\manifest.json", encoding="utf-8"))
        for i, elem in enumerate(data["payload"]):
            typ = regex.findall(r"output\/DiscordQueue\/\K\w+\/??", data["payload"][i]["audio_path"])
            if len(typ) == 0:
                typ = regex.findall(r"output\/Random\/\K\w+\/??", data["payload"][i]["audio_path"])[0]
                data["payload"][i]["audio_path"] = regex.sub(fr"output\/Random\/{typ}\/\d+", f"output/Random/{typ}/{idx+1}", data["payload"][i]["audio_path"])
            else:
                data["payload"][i]["audio_path"] = regex.sub(fr"output\/DiscordQueue\/{typ[0]}\/\d+", f"output/Random/{typ[0]}/{idx+1}", data["payload"][i]["audio_path"])

        json.dump(data, open(f"{dirnam}\\{idx+1}\\manifest.json", mode="w", encoding="utf-8"), ensure_ascii=False, indent=4)


if __name__ == "__main__":
    iterate_over_text(fr"output\Random\TOPIC")
    iterate_over_text(fr"output\Random\CHAT")

    #iterate_over_text(fr"output\Random\STANDUP")
    #iterate_over_mashups(fr"output\Random\MASHUP")
