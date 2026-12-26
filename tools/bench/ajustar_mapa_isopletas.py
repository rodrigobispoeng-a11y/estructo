"""VN.7, D-4013: ajusta latitude e longitude ao desenho das isopletas e imprime os coeficientes de `estructo/normas/municipios.py`.

O desenho é dividido em regiões pelo contorno e pelas divisas. Cada região é do estado que tem mais sedes nela, e o ajuste reduz a distância de cada
sede à região do seu estado, com o mesmo peso para todos os estados. python tools/bench/ajustar_mapa_isopletas.py"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.optimize import least_squares

ESCALA, MARGEM = 12, 2.0                                    # pixels por unidade do desenho; folga em volta


def main() -> None:
    from estructo.normas.isopletas import ler_mapa
    from estructo.normas.municipios import municipios
    mapa = ler_mapa()
    x0, y0, x1, y1 = (a + s * MARGEM for a, s in zip(mapa.limites, (-1, -1, 1, 1)))
    imagem = Image.new("L", (int((x1 - x0) * ESCALA), int((y1 - y0) * ESCALA)), 0)
    lapis = ImageDraw.Draw(imagem)
    for linha in mapa.contornos + mapa.divisas:
        lapis.line([((x - x0) * ESCALA, (y - y0) * ESCALA) for x, y in linha], fill=255, width=4)
    regioes, total = ndimage.label(np.array(imagem) == 0)
    tamanho = ndimage.sum(np.ones_like(regioes), regioes, range(1, total + 1))

    sedes = [m for _nome, m in municipios() if m.longitude < -34.5]        # sem Fernando de Noronha
    estado = np.array([m.uf for m in sedes])
    u, v = (np.array([m.longitude for m in sedes]) + 54) / 20, (np.array([m.latitude for m in sedes]) + 14) / 20
    termos = np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], 1)
    peso = 1 / np.sqrt([(estado == e).sum() for e in estado])
    ajuste = np.zeros((6, 2))
    ajuste[0], ajuste[1, 0], ajuste[2, 1] = (731.0, 361.2), 53.0, 51.6     # pelos extremos do país
    for _volta in range(3):
        px = (termos @ ajuste - (x0, y0)) * ESCALA
        em = regioes[np.clip(px[:, 1].astype(int), 0, regioes.shape[0] - 1), np.clip(px[:, 0].astype(int), 0, regioes.shape[1] - 1)]
        dono = {}
        for r in range(1, total + 1):
            if r != regioes[0, 0] and tamanho[r - 1] >= 60:
                partes = {e: ((em == r) & (estado == e)).sum() / (estado == e).sum() for e in np.unique(estado)}
                melhor = max(partes, key=partes.get)
                if partes[melhor] > 0:
                    dono[r] = melhor
        longe = {e: ndimage.distance_transform_edt(~ndimage.binary_dilation(np.isin(regioes, [r for r in dono if dono[r] == e]), iterations=2)) / ESCALA
                 for e in set(dono.values())}

        def erro(p, longe=longe):
            px = (termos @ p.reshape(6, 2) - (x0, y0)) * ESCALA
            saida = np.zeros(len(u))
            for e, campo in longe.items():
                i = estado == e
                saida[i] = ndimage.map_coordinates(campo, [px[i, 1], px[i, 0]], order=1, mode="nearest")
            return np.concatenate([saida * peso, 1e-4 * p[6:]])
        ajuste = least_squares(erro, ajuste.ravel(), diff_step=1e-4, max_nfev=60).x.reshape(6, 2)
    e = erro(ajuste.ravel())[:len(u)] / peso
    print(tuple(tuple(round(float(c), 3) for c in linha) for linha in ajuste))
    print(f"{len(longe)} estados; {100 * (e < 0.01).mean():.0f} % das sedes na região do estado; distância média {e.mean():.2f}, p99 {np.percentile(e, 99):.2f}")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    main()
