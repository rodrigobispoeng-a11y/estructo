"""VN.5: confere os vértices das Figuras 12 a 18 da NBR 6123:2023 gravados em `estructo/cargas/vento_reticulados.py` contra as imagens da norma.

python tools/digitalizacao_ca/reticulados.py <pasta>, com q66_1.png (Figura 12), q67_1.png (13), q68_1.png (14), q69_1.png (15), q70_1.png (16), q70_2.png (17)
e q71_1.png (18): as imagens embutidas nas páginas do PDF. Elas não vão para o repositório (direito autoral). Para cada curva, mostra o maior
desvio, em unidades do eixo vertical, entre o valor gravado e o centro do traço mais próximo."""
import math
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    import numpy as np
    from PIL import Image

    from estructo.cargas import vento_reticulados as vt

    def conferir(arquivo, x_de, eixo_y, curvas) -> None:
        """`x_de(x)`: o pixel da abscissa; `eixo_y`: dois pares (pixel, valor); `curvas`: nome → (função, abscissas)."""
        a = np.asarray(Image.open(os.path.join(sys.argv[1], arquivo)).convert("L")).astype(int)
        (p0, v0), (p1, v1) = eixo_y
        for nome, (f, xs) in curvas.items():
            desvios = []
            for x in xs:
                y = p0 + (f(x) - v0) * (p1 - p0) / (v1 - v0)
                linhas = np.where(a[:, round(x_de(x))] < 120)[0]
                grupos = np.split(linhas, np.where(np.diff(linhas) > 1)[0] + 1)
                desvios.append(min(abs(g.mean() - y) for g in grupos if len(g)) * abs(v1 - v0) / abs(p1 - p0))
            print(f"{arquivo} {nome}: desvio máximo {max(desvios):.3f}")

    def decadas(p4, p5, p6):
        return lambda re: p4 + (p5 - p4) * math.log10(re / 1e4) if re < 1e5 else p5 + (p6 - p5) * math.log10(re / 1e5)
    fis = [k / 40 + 0.013 for k in range(39)]
    subida, patamar = [2.7e5, 3.3e5, 4.5e5, 7.3e5, 1.1e6, 1.4e6, 1.75e6], [1.3e4, 2.5e4, 5.5e4, 9.5e4]
    conferir("q66_1.png", lambda f: 135.5 + 610 * f, ((336, 1.5), (32, 2.0)), {"Figura 12": (lambda f: vt.ca_reticulado(f, None), fis)})
    conferir("q68_1.png", lambda f: 659 + 537.5 * f, ((601, 0.0), (64.5, 1.0)), {
        f"Figura 14, e/h = {e}": (lambda f, e=e: vt.protecao(f, e), [f for f in fis if vt.protecao(f, e) < 1.0]) for e, _v in vt.ETA_EM_06[:-1]})
    conferir("q69_1.png", lambda f: 411 + 500 * f, ((549, 1.5), (24, 3.6)), {
        f"Figura 15, {s}": (lambda f, s=s: vt.ca_torre(s, f, None, False), fis) for s in vt.FIGURA_15})
    conferir("q67_1.png", decadas(228, 653.5, 1088.5), ((820.5, 0.0), (33.5, 1.2)), {
        f"Figura 13, {c[0]}": (lambda re, f=c[0]: vt.ca_reticulado(f, re), patamar + [2.3e5, 2.36e5] + subida) for c in vt.FIGURA_13.curvas})
    conferir("q70_1.png", decadas(194, 552, 918.5), ((736.5, 1.0), (17.5, 2.3)), {
        f"Figura 16, {c[0]}": (lambda re, f=c[0]: vt.ca_torre(vt.QUADRADA, f, re, False), patamar + [1.35e5, 1.6e5, 1.8e5, 2.1e5] + subida) for c in vt.CURVAS_16})
    conferir("q70_2.png", decadas(184, 577, 978.5), ((742.5, 1.2), (15.5, 2.4)), {
        f"Figura 17, {c[0]}": (lambda re, f=c[0]: vt.ca_torre(vt.QUADRADA, f, re, True), patamar + [1.95e5, 2.1e5, 2.3e5] + subida) for c in vt.FIGURA_17.curvas})
    conferir("q71_1.png", decadas(180, 558, 944.5), ((730.5, 0.4), (29.5, 1.6)), {
        f"Figura 18, {c[0]}": (lambda re, f=c[0]: vt.ca_torre(vt.TRIANGULAR, f, re, False), patamar + [2.05e5, 2.2e5, 2.35e5] + subida) for c in vt.FIGURA_18.curvas})
