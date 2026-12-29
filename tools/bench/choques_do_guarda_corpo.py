"""AS.11n: «Conferir modelo» em guarda-corpos e escadas helicoidais de medidas sorteadas, nos exemplos da biblioteca de ligações.

QT_QPA_PLATFORM=offscreen python tools/bench/choques_do_guarda_corpo.py [semente] [quantos]        imprime {(tipo, peças): em quantos modelos}"""
import random
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]

HELICOIDAL = {"diametro_total": (1.4, 1.6, 1.8, 2.2), "por_volta": (12, 13, 14, 16), "altura_gc": (0.92, 1.1, 1.3), "altura": (2.2, 2.7, 3.2, 4.0),
              "montante": ("TC 33,70 × 2,00", "TC 42,20 × 3,00", "TC 48,30 × 3,00"), "corrimao": ("TC 42,20 × 3,00", "TC 48,30 × 3,00"),
              "travessa": ("TC 33,70 × 2,00", "TC 42,20 × 3,00", "TC 48,30 × 2,00")}
GUARDA_CORPO = {"t_placa": (8.0, 9.5, 12.5, 16.0, 19.0, 25.0), "rodape": (50.0, 100.0, 150.0), "t_rodape": (4.75, 6.35), "diametro": ('1/2"', '5/8"'),
                "vao_poste": (0.8, 1.2), "vao_escada": (0.8, 1.2), "montante": ("TQ 50 × 3,00", "TQ 60 × 3,00", "TC 42,20 × 3,00"), "lado": ("À esquerda", "À direita")}


def main(semente: int, quantos: int) -> None:
    from estructo.aco import conferencia_modelo as cf
    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.vista_trabalho.figura_da_ligacao import _escada, exemplo
    sorte, achados, feitos, recusas = random.Random(semente), Counter(), Counter(), Counter()
    for k in range(quantos):
        m = ct.POR_ID[("helicoidal", "guarda-corpo", "helicoidal-horaria", "guarda-corpo-balaustres")[k % 4]]
        projeto, e, ids = exemplo(m)
        valores = {c: sorte.choice(x) for c, x in (HELICOIDAL if m.por_pontos else GUARDA_CORPO).items()}
        c = _escada(m, "EH1") if m.por_pontos else cj.ConjuntoMetalico("GC1", m.tipo, [], (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), ids, m.parametros())
        c.parametros.update(valores, **({"subida": cj.PELA_ALTURA} if m.por_pontos else {}))
        try:
            cm.Historico(projeto).executar(cj.lancar(e, c))
        except (cj.ConjuntoInvalido, cm.ComandoRecusado) as erro:
            recusas[str(erro)] += 1
            continue
        feitos[m.tipo] += 1
        achados.update({(x.tipo, *sorted({"".join(q for q in n.replace("-", ".").split(".")[-1] if q.isalpha())[:2] for n in x.nomes}))
                        for x in cf.conferir(e) if x.tipo != cf.SEM_LIGACAO})
    print(f"semente {semente}: {dict(feitos)}; achados: {dict(achados)}; recusas: {dict(recusas)}")


if __name__ == "__main__":
    main(*(int(a) for a in (sys.argv[1:] + ["1", "24"][len(sys.argv) - 1:])[:2]))
