"""2D 'Movie Universe' projection of the REAL stored embeddings (PCA + KMeans). Approximate: 384-D -> 2-D loses information."""
from __future__ import annotations
import numpy as np
from collections import Counter
from sklearn.manifold import TSNE
from sklearn.cluster import KMeans

def compute_universe(db, vs, n_clusters=8):
    X = np.asarray(vs.vectors, dtype=np.float64)
    xy = TSNE(n_components=2, perplexity=12, init='pca', metric='cosine', random_state=7).fit_transform(X)
    xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0) + 1e-9)
    km = KMeans(n_clusters=min(n_clusters, len(X)), random_state=7, n_init=10).fit(X)
    clusters = []
    for c in range(km.n_clusters):
        idx = [i for i, l in enumerate(km.labels_) if l == c]
        g = Counter(x for i in idx for x in db.movies[i].genres).most_common(2)
        mo = Counter(x for i in idx for x in db.movies[i].mood).most_common(1)
        label = " / ".join([x for x, _ in g] + [x for x, _ in mo])
        clusters.append(dict(id=c, label=label, size=len(idx), cx=float(xy[idx, 0].mean()), cy=float(xy[idx, 1].mean())))
    nodes = [dict(id=m.id, title=m.title, year=m.year, genres=m.genres, mood=m.mood[:3], x=round(float(xy[i, 0]), 4), y=round(float(xy[i, 1]), 4), cluster=int(km.labels_[i]))
             for i, m in enumerate(db.movies)]
    return dict(nodes=nodes, clusters=clusters, method="t-SNE (cosine, perplexity 12, PCA init, fixed seed) of the stored embeddings; KMeans clusters computed on the full-dimensional vectors",
                disclaimer="Approximate 2-D projection: distances on screen only roughly reflect semantic similarity. Cluster labels are auto-derived from the most common genres/moods.")
