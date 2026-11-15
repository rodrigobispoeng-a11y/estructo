"""Geometria plana em metros; polígonos simples, sem furos."""
from math import cos, sin, radians, pi, hypot, isfinite

EPS = 1e-10


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def on_segment(p, a, b):
    return abs(cross(a, b, p)) <= EPS and all(
        min(a[i], b[i])-EPS <= p[i] <= max(a[i], b[i])+EPS for i in (0, 1))


def intersects(a, b, c, d):
    u, v, w, z = cross(a, b, c), cross(a, b, d), cross(c, d, a), cross(c, d, b)
    if ((u > EPS and v < -EPS) or (u < -EPS and v > EPS)) and \
       ((w > EPS and z < -EPS) or (w < -EPS and z > EPS)):
        return True
    return any((on_segment(c, a, b), on_segment(d, a, b),
                on_segment(a, c, d), on_segment(b, c, d)))


def edges(points):
    return zip(points, points[1:]+points[:1])


def moments(points):
    """A, ∫x, ∫y, ∫x², ∫xy, ∫y². Exato para polígonos."""
    sums = [0.0]*6
    for (x, y), (u, v) in edges(points):
        k = x*v-u*y
        terms = (k/2, (x+u)*k/6, (y+v)*k/6,
                 (x*x+x*u+u*u)*k/12,
                 (2*x*y+x*v+u*y+2*u*v)*k/24,
                 (y*y+y*v+v*v)*k/12)
        sums = [a+b for a, b in zip(sums, terms)]
    return tuple(-a for a in sums) if sums[0] < 0 else tuple(sums)


def validate_polygon(points):
    if not isinstance(points, list) or not 3 <= len(points) <= 100:
        raise ValueError("Polígono: informe de 3 a 100 vértices, sem repetir o primeiro.")
    for p in points:
        if not isinstance(p, (list, tuple)) or len(p) != 2 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v) for v in p):
            raise ValueError("Polígono: cada vértice deve conter x e y finitos.")
    if len(set(tuple(p) for p in points)) != len(points):
        raise ValueError("Polígono: vértices repetidos.")
    for i, (a, b) in enumerate(edges(points)):
        if hypot(b[0]-a[0], b[1]-a[1]) < 1e-8:
            raise ValueError("Polígono: aresta degenerada.")
        for j, (c, d) in enumerate(edges(points)):
            if j <= i or j == i+1 or (i == 0 and j == len(points)-1):
                continue
            if intersects(a, b, c, d):
                raise ValueError("Polígono: contorno com autointerseção.")
    if moments(points)[0] <= 1e-10:
        raise ValueError("Polígono: área nula ou muito pequena.")


def contains(point, polygon):
    inside = False
    x, y = point
    for a, b in edges(polygon):
        if on_segment(point, a, b):
            return True
        if (a[1] > y) != (b[1] > y):
            if x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
                inside = not inside
    return inside


def distance_segment(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)


def outline(column, steps=96):
    """Círculo discretizado somente para desenho; colisões usam raio exato."""
    shape = column['shape']
    if shape == 'Retangular':
        w, h = column['width']/2, column['depth']/2
        pts = [(-w, -h), (w, -h), (w, h), (-w, h)]
    elif shape == 'Circular':
        r = column['diameter']/2
        pts = [(r*cos(2*pi*i/steps), r*sin(2*pi*i/steps)) for i in range(steps)]
    else:
        pts = column['vertices']
    c, s = cos(radians(column['angle'])), sin(radians(column['angle']))
    return [(column['x']+c*x-s*y, column['y']+s*x+c*y) for x, y in pts]


def columns_overlap(a, b):
    if a['shape'] == 'Circular' and b['shape'] == 'Circular':
        return hypot(a['x']-b['x'], a['y']-b['y']) <= (a['diameter']+b['diameter'])/2+EPS
    if b['shape'] == 'Circular':
        a, b = b, a
    pb = outline(b)
    if a['shape'] == 'Circular':
        center = (a['x'], a['y'])
        return contains(center, pb) or any(distance_segment(center, u, v) <= a['diameter']/2+EPS for u, v in edges(pb))
    pa = outline(a)
    return any(intersects(u, v, w, z) for u, v in edges(pa) for w, z in edges(pb)) or contains(pa[0], pb) or contains(pb[0], pa)


def clip_positive(points, coefficients):
    """Recorta pelo semiplano a+bx+cy >= 0 (Sutherland–Hodgman)."""
    a, b, c = coefficients
    result = []
    for p, q in edges(points):
        fp, fq = a+b*p[0]+c*p[1], a+b*q[0]+c*q[1]
        if fp >= 0:
            result.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp/(fp-fq)
            result.append((p[0]+t*(q[0]-p[0]), p[1]+t*(q[1]-p[1])))
    return result
