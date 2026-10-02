import glob
import json
import regex


UNPINNED_PATH_PATTERN = r"output\/(?:Discord|Telegram|DiscordQueue|TelegramBot|Random)"


def iterate_over_manifests(root_dir):
    manifests = glob.glob("*/*/manifest.json", root_dir=root_dir)

    print(f"Going to iterate over {root_dir}...")
    for manifest_path in manifests:
        pinned_path = fr"{root_dir}\{manifest_path}"

        with open(pinned_path, encoding="utf-8") as manifest:
            data = json.load(manifest)

            was_processed = False
            for i, _ in enumerate(data["payload"]):
                is_applicable = len(regex.findall(UNPINNED_PATH_PATTERN, data["payload"][i]["audio_path"])) > 0

                if is_applicable:
                    data["payload"][i]["audio_path"] = regex.sub(UNPINNED_PATH_PATTERN, "pinned", data["payload"][i]["audio_path"])
                    was_processed = True

        if was_processed:
            json.dump(data, open(pinned_path, mode="w", encoding="utf-8"), ensure_ascii=False, indent=4)
            print(f"{pinned_path} was processed!")


if __name__ == "__main__":
    iterate_over_manifests("pinnedGI")
    iterate_over_manifests("pinnedHSR")
