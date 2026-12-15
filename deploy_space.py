# deploy_space.py
# Uploads the CleanClaim demo to a Hugging Face Space.
# Run it again whenever you change the app.

from huggingface_hub import HfApi

SPACE_ID = "Vigaa2023/cleanclaim"

api = HfApi()
api.create_repo(SPACE_ID, repo_type="space", space_sdk="gradio", exist_ok=True)

# 1. The app, our code and the app data (only these files, nothing else)
api.upload_folder(
    repo_id=SPACE_ID,
    repo_type="space",
    folder_path=".",
    allow_patterns=["app.py", "src/*.py", "app_data/*"],
    commit_message="Update CleanClaim demo",
)

# 2. The Space's own README (settings) and requirements
api.upload_folder(
    repo_id=SPACE_ID,
    repo_type="space",
    folder_path="space",
    commit_message="Update Space settings",
)

print("Done! Open: https://huggingface.co/spaces/" + SPACE_ID)