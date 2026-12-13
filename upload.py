import pickle
import os
from datetime import datetime, timezone
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def load_creds():
    with open("token.pkl", "rb") as f: return pickle.load(f)

def get_title():
    title_file = os.environ.get("TITLE_FILE", "title.txt")
    if os.path.exists(title_file):
        with open(title_file, "r", encoding="utf-8") as f:
            title = f.read().strip()
            if title:
                return title
    raise FileNotFoundError(f"ملف عنوان الفيديو غير موجود أو فارغ: {title_file}")

def post_comment(youtube, video_id):
    comment = """🌿 إذا لامست هذه التلاوة قلبك، فلا تنسَ دعم القناة بالاشتراك والإعجاب، ومشاركة الفيديو ليصل القرآن إلى أكبر عدد ممكن.

ولا تنسوا أهلنا في غزة من الدعاء والتضامن. نسأل الله أن يفرّج عنهم ويحفظهم.

#نسمات_القرآن #غزة #فلسطين"""
    return youtube.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": video_id,
                "topLevelComment": {
                    "snippet": {"textOriginal": comment}
                }
            }
        }
    ).execute()


def upload_video(file_path, title, description, publish_at=None):
    if not os.path.exists(file_path): raise FileNotFoundError(file_path)
    youtube = build("youtube", "v3", credentials=load_creds())
    status = {"privacyStatus": "private" if publish_at else "public", "selfDeclaredMadeForKids": False}
    if publish_at:
        dt = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
        if dt <= datetime.now(timezone.utc): raise ValueError("PUBLISH_AT must be in the future")
        status["publishAt"] = dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    response = youtube.videos().insert(part="snippet,status", body={"snippet":{"title":title,"description":description,"categoryId":"22"},"status":status}, media_body=MediaFileUpload(file_path, resumable=True)).execute()
    url = "https://www.youtube.com/watch?v=" + response["id"]
    print("Scheduled:", status.get("publishAt", "public now"))
    print("Title:", title)
    print(url)
    if not publish_at:
        try:
            post_comment(youtube, response["id"])
            print("Comment posted. Pin it manually in YouTube Studio.")
        except Exception as exc:
            print("WARNING: Video uploaded, but the comment could not be posted:", exc)
            print("Check the OAuth permissions/scopes and try again.")
    else:
        print("Scheduled video: the automatic comment was skipped; post it after publication.")
    with open("youtube_url.txt", "w", encoding="utf-8") as f: f.write(url)
    return response["id"], url

if __name__ == "__main__":
    description = """#quran #shorts #قرآن #islam

لا تنسوا أهلنا في غزة، فالدعاء والتضامن ونصرة المظلوم واجب إنساني.

#ادخلوا_الكرافانات_إلى_غزة_فوراً
#غزة #فلسطين #أوقفوا_الحصار #Gaza #Palestine"""
    upload_video(os.environ.get("VIDEO_FILE","Quran_Shorts.mp4"), get_title(), description, os.environ.get("PUBLISH_AT","").strip() or None)
