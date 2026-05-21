import json
import os
from core.models.waste import Waste


def load_json(path: str) -> list[object]: 
    
    if not os.path.exists(path):
        return [] 

    try:
        with open(path, "r") as file:
            data = json.load(file)
            return data
    except:
        # File exists but is empty or corrupted
        return [] 


def save_json(path: str, data: object):
    temp_path = path + ".tmp"
    try:
        with open(temp_path, "w") as file:
            json.dump(data, file, indent=4)
        os.replace(temp_path, path)
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise e


def remove_from_json(target_id: str, path: str) -> bool:
    if not os.path.exists(path):
        return False

    try:
        with open(path, "r") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError("JSON structure must be a list of objects")

        original_length = len(data) # type:ignore
        data = [item for item in data if item.get("id") != target_id] # type: ignore

        if len(data) == original_length: # type: ignore
            return False  

        with open(path, "w") as file:
            json.dump(data, file, indent=4)

        return True

    except json.JSONDecodeError:
        return False


def add_to_json(new_entry: dict, path: str) -> None: # type: ignore

    if os.path.exists(path):
        try:
            with open(path, "r") as file:
                data = json.load(file)
        except json.JSONDecodeError:
            data = []
    else:
        data = []

    if not isinstance(data, list):
        raise ValueError("JSON structure must be a list of objects")

    data.append(new_entry) # type: ignore

    with open(path, "w") as file:
        json.dump(data, file, indent=4)


def findWaste(waste_id: str, json_path: str) -> Waste:
    with open(json_path, "r") as file:
        data = json.load(file)

    for item in data:
        if item["id"] == waste_id:
            waste = Waste(
                waste_type=item["waste_type"],
                id=item["id"],
                volume=item["volume"]
            )
            waste.pollution = item.get("pollution", 0)
            return waste

    raise ValueError(f"Waste with ID '{waste_id}' not found.")
