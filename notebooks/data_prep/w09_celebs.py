"""Build the W09 (Image Embeddings) celebrity look-alike data: gs://qm2/2627/w09/celebs.parquet.

Source: Hugging Face dataset ares1123/celebrity_dataset ("Celebrity 1000", 256x256 face crops).
One photo per celebrity: the first one in which OpenCV YuNet finds a face.
Columns: name, photo (96x96 JPEG bytes), embedding (the 128-number OpenCV SFace embedding, not normalised).
Build on ce-ai-1 (find.onnx and embed.onnx from the OpenCV model zoo must be in the working folder).
Upload from mba: UPLOAD=1 python w09_celebs.py --upload-only
"""
import io, json, os, sys, urllib.request
import numpy as np, pandas as pd

OUT = "celebs.parquet"
if "--upload-only" not in sys.argv:
    import cv2, pyarrow.parquet as pq
    from PIL import Image, ImageOps
    url = "https://huggingface.co/datasets/ares1123/celebrity_dataset/resolve/main/data/train-00000-of-00001.parquet"
    table = pq.read_table(io.BytesIO(urllib.request.urlopen(url).read()))
    names = json.loads(table.schema.metadata[b"huggingface"])["info"]["features"]["label"]["names"]
    finder = cv2.FaceDetectorYN.create("find.onnx", "", (384, 384), 0.7)
    model = cv2.FaceRecognizerSF.create("embed.onnx", "")
    rows, done = [], set()
    for pic, label in zip(table.column("image").to_pylist(), table.column("label").to_pylist()):
        if label in done:
            continue
        photo = Image.open(io.BytesIO(pic["bytes"])).convert("RGB")
        px = cv2.cvtColor(np.array(ImageOps.expand(photo, 64)), cv2.COLOR_RGB2BGR)
        finder.setInputSize((px.shape[1], px.shape[0]))
        faces = finder.detect(px)[1]
        if faces is None:
            continue
        v = model.feature(model.alignCrop(px, max(faces, key=lambda f: f[2] * f[3]))).flatten()
        buf = io.BytesIO()
        photo.resize((96, 96)).save(buf, "JPEG", quality=85)
        rows.append({"name": names[label], "photo": buf.getvalue(), "embedding": v.round(4).tolist()})
        done.add(label)
    pd.DataFrame(rows).to_parquet(OUT, index=False)
    print(len(rows), "celebrities;", os.path.getsize(OUT) // 1000, "kB")
if os.environ.get("UPLOAD"):
    from google.cloud import storage
    storage.Client(project="global-fishing-watch").bucket("qm2").blob("2627/w09/" + OUT).upload_from_filename(OUT)
    print("uploaded https://storage.googleapis.com/qm2/2627/w09/" + OUT)

# Assessed question file (data/assessed/w09_celebs.parquet, served by the course site):
# the same table, shuffled, with one planted error: a copy of Brad Pitt's row named "brad pitt".
if "--assessed" in sys.argv:
    d = pd.read_parquet(OUT)
    copy = d[d["name"] == "Brad Pitt"].copy()
    copy["name"] = "brad pitt"
    d = pd.concat([d, copy]).sample(frac=1, random_state=9).reset_index(drop=True)
    d.to_parquet("w09_celebs_assessed.parquet", index=False)
    print("assessed file:", len(d), "rows")
