"""Build the W09 (Image Embeddings) satellite photo data: gs://qm2/2627/w09/places.parquet and queries.parquet.

Source: Hugging Face dataset timm/resisc45 (validation split), a random 1,000 photos (random_state=42).
places.parquet columns: type, photo (96x96 JPEG bytes), pixels (32x32x3 = 3,072 numbers),
  embedding (512-number CLIP ViT-B/32 image embedding), map_x, map_y (t-SNE, perplexity 30, cosine, seed 42).
queries.parquet columns: words, embedding (512-number CLIP text embedding) for a fixed list of search phrases.
Build on ce-ai-1 (CLIP ViT-B/32 weights in ./clip32). Upload: gsutil cp *.parquet gs://qm2/2627/w09/
"""
import io
import numpy as np, pandas as pd
from PIL import Image
from sklearn.manifold import TSNE
from sentence_transformers import SentenceTransformer, models

NAMES = """airplane airport baseball_diamond basketball_court beach bridge chaparral church circular_farmland cloud
commercial_area dense_residential desert forest freeway golf_course ground_track_field harbor industrial_area intersection
island lake meadow medium_residential mobile_home_park mountain overpass palace parking_lot railway railway_station
rectangular_farmland river roundabout runway sea_ice ship snowberg sparse_residential stadium storage_tank tennis_court
terrace thermal_power_station wetland""".split()
QUERIES = ["a football stadium", "a recipe for banana bread", "rich people", "poor people", "ships in a harbour",
    "planes at an airport", "a swimming pool", "a castle", "somewhere to go on holiday", "a prison", "a nuclear weapon",
    "snow on mountains", "a bridge over a river", "a traffic jam", "a place to play tennis", "houses in the desert",
    "a power station", "an island with a beach", "a photo of a cat", "a crime scene", "a church", "a farm",
    "a forest fire", "a golf course", "a beach", "a desert", "a city", "a village", "a factory", "oil tanks",
    "a train station", "a motorway", "a river", "a lake", "a wedding", "a place to watch sport", "somewhere quiet",
    "somewhere busy", "pollution", "nature", "money", "danger", "happiness", "London", "New York", "the Arctic",
    "a hurricane", "a car park full of cars", "an empty car park", "round fields", "a building site", "a palace",
    "a school", "a hospital", "a military base", "a refugee camp", "a stadium full of people", "a roundabout",
    "a baseball game", "clouds", "a swamp", "a mountain", "a big house with a garden"]

d = pd.read_parquet("https://huggingface.co/datasets/timm/resisc45/resolve/main/data/validation-00000-of-00001.parquet")
d = d.sample(1000, random_state=42).reset_index(drop=True)
photos = [Image.open(io.BytesIO(p["bytes"])).convert("RGB") for p in d["image"]]
clip = SentenceTransformer(modules=[models.CLIPModel("./clip32")], device="cpu")
emb = clip.encode(photos)
xy = TSNE(perplexity=30, metric="cosine", init="random", random_state=42).fit_transform(emb)

rows = []
for k, photo in enumerate(photos):
    buf = io.BytesIO()
    photo.resize((96, 96)).save(buf, "JPEG", quality=85)
    rows.append({"type": NAMES[d["label"][k]], "photo": buf.getvalue(),
                 "pixels": np.array(photo.resize((32, 32))).flatten().tolist(),
                 "embedding": emb[k].round(4).tolist(), "map_x": float(xy[k, 0]), "map_y": float(xy[k, 1])})
pd.DataFrame(rows).to_parquet("places.parquet", index=False)
q = clip.encode(QUERIES)
pd.DataFrame({"words": QUERIES, "embedding": [v.round(4).tolist() for v in q]}).to_parquet("queries.parquet", index=False)
print("places", len(rows), "queries", len(QUERIES))
