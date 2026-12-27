"""TK.4d no Tekla de verdade (modelo de teste EST-..., Windows): a forma, as faixas e as armaduras feitas lá, trazidas ao detalhe e reenviadas.

    python tools/bench/tekla_armaduras_forma.py [--faixas]

Envia o edifício-exemplo com as armaduras de dois detalhes e a viga V1 de uma obra de teste (apaga do modelo as peças de rodadas anteriores do
Estructo), muda-as com `tekla_mudar_armadura.cs` e confere. Não salva o modelo. `--faixas`: só os estribos.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(Path(__file__).parent)]

from estructo.aplicacoes import detalhar as dt                           # noqa: E402
from estructo.desenho import relacao_ferros as rf                        # noqa: E402
from estructo.modelo import arquivo, comandos                            # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from tekla_armaduras_mudadas import enviar, mudar, trazer                # noqa: E402


def resumo(e):
    for d in e.documentos:
        print(d.nome, d.verificacao, [(p.marca, p.bitola_mm, p.quantidade, p.espacamento_cm, p.comprimento_cm) for p in rf.posicoes(d)])


def main():
    if not str(ponte.estado().get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo = ponte.catalogo()
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] in ("S3", "P2")]
    enviar(e, catalogo, substituir=True, apagar=True)
    trazer(e, catalogo)                                            # esperado: nada mudou
    if "--faixas" not in sys.argv:
        mudar("S3", "N1", "aba=100")
        mudar("S3", "N2", "nova=REFORCO")
    mudar("P2", "N2", "passo=100")                                 # N2 e N3 têm uma chamada só: mudam juntas
    mudar("P2", "N3", "passo=100")
    trazer(e, catalogo)                                            # S3 N1 com C=722, S3 N3 nova e P2 N2 e N3 em todos os lances
    resumo(e)
    trazer(e, catalogo)                                            # nada mudou
    enviar(e, catalogo)                                            # a N3 não é repetida
    trazer(e, catalogo)                                            # nada mudou

    from test_fatia_viga_grelha import caso
    projeto, v, _t, _v = caso(q=45.0)
    comandos.aplicar(v, dt.detalhar(projeto, v, ("vigas",)).diferenca)
    enviar(v, catalogo, substituir=True, apagar=True)
    trazer(v, catalogo)                                            # as três faixas do N4, com a barra repetida nas junções: nada mudou
    mudar("V1", "N4", "passo=200", "meio")
    trazer(v, catalogo)                                            # só a faixa do meio
    resumo(v)
    trazer(v, catalogo)                                            # nada mudou


if __name__ == "__main__":
    main()
