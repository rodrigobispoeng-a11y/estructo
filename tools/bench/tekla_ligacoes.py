"""TK.5 no Tekla de verdade: envia ao modelo de teste aberto (EST-...) um galpão com as macros de ligação, lê de volta e compara chapas, parafusos e
soldas com os do Estructo; reenvia e, no fim, tira do modelo só o que pôs.

    python tools/bench/tekla_ligacoes.py [--deixar]
"""
import sys
import time
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.geometria import ligacoes_metalicas as gl                  # noqa: E402
from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import barras_metalicas as bm                       # noqa: E402
from estructo.modelo import comandos as cmd                              # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo import ligacoes_modelo as lm                        # noqa: E402
from estructo.modelo.pre_moldado import METALICA                         # noqa: E402
from estructo.tekla import atualizar_ligacoes as al                      # noqa: E402
from estructo.tekla import ligacoes as lt                                # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar, mudou_no_tekla                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402

MEU = "LIG-"


def edificio(x0=120.0, com_ligacoes=True):
    f, m = Pavimento("Fundação", 0.0, 0.0, "Fundação", id=MEU + "F"), Pavimento("Mezanino", 4.0, 4.0, "Tipo", id=MEU + "M")
    e = Edificio(nome="OBRA-1", id=MEU + "OBRA", tipo_estrutura=METALICA, pavimentos=[f, m])
    for k, (x, y) in enumerate(((0, 0), (6, 0), (0, 5), (6, 5)), start=1):
        e.pilares.append(el.Pilar(f"P{k}", id=f"{MEU}P{k}", x=x0 + x, y=float(y), nasce_pavimento_id=f.id, morre_pavimento_id=m.id,
                                  lances=[el.LancePilar(m.id, perfil="HP 250 × 62,0")]))
    m.vigas = [el.Viga("V1", id=MEU + "V1", pontos=[(x0, 0.0), (x0 + 6, 0.0)], perfil="W 310 × 38,7"),
               el.Viga("V2", id=MEU + "V2", pontos=[(x0, 5.0), (x0 + 6, 5.0)], perfil="W 310 × 38,7"),
               el.Viga("V3", id=MEU + "V3", pontos=[(x0 + 2, 0.0), (x0 + 2, 5.0)], perfil="W 200 × 15,0")]
    e.barras_metalicas = [bm.BarraMetalica("D1", id=MEU + "D1", inicio=(x0, 0.0, 0.3), fim=(x0 + 6, 0.0, 3.6), perfil='L 2" × 1/4"', funcao="Contraventamento")]
    if not com_ligacoes:
        return e
    todos = {x.id: x for x in (*e.pilares, *m.vigas, *e.barras_metalicas)}
    for tipo, pecas, valores in ((lm.BASE, ("P1", "P2", "P3", "P4"), {"furos_graute": "2"}), (lm.TOPO, ("V1", "P1", "P2"), {}), (lm.SIMPLES, ("V3", "V1", "V2"), {}),
                                 (lm.TALAS, ("V2",), {"posicao": 4000.0}), (lm.NO, ("D1", "P1"), {}), (lm.ENRIJECEDORES, ("V1",), {"posicao": 4500.0})):
        novas = gl.candidatas(e, tipo, [todos[MEU + i].id for i in pecas], valores)
        cmd.aplicar(e, lm.lancar(e, novas))
    # ids com o prefixo, para achar e tirar depois
    for campo in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas"):
        novos = {x.id: f"{MEU}{x.nome}" for x in getattr(e, campo)}
        for x in getattr(e, campo):
            x.id = novos[x.id]
        for s in e.soldas_metalicas:
            s.principal, s.secundarias = novos.get(s.principal, s.principal), [novos.get(i, i) for i in s.secundarias]
        for g in e.ligacoes_metalicas:
            g.criadas = {k: novos.get(i, i) for k, i in g.criadas.items()}
    return e


def meus(lido):
    pecas = [p for p in lido["pecas"] if p["id"].startswith(MEU)]
    return {**lido, "malhas": [], "pecas": pecas, **{k: [d for d in lido[k] if d["id"].startswith(MEU)] for k in ("parafusos", "soldas")}}


def comparar(e, lido, envio):
    feito = meus(lido)
    print("peças", len(feito["pecas"]), "de", len(envio["pecas"]), Counter(p["tipo"].split(":")[0] for p in feito["pecas"]))
    print("mudadas:", [(p["nome"], p["base"], p["perfil"]) for p in feito["pecas"] if mudou_no_tekla(p)][:8])
    volume = {p["id"]: p["volume"] for p in envio["pecas"] if p["tipo"] == lt.CHAPA}
    print("volume das chapas (cm³), Estructo e Tekla:", [(p["nome"], round(volume[p["id"]] / 1e3), round(p["volume"] / 1e3)) for p in feito["pecas"] if p["id"] in volume][:8])
    for k in ("parafusos", "soldas"):
        print(k, len(feito[k]), "de", len(envio[k]), "mudados:", [(d["nome"], d["resumo"], lt.resumo_dos_parafusos(d) if k == "parafusos" else lt.resumo_da_solda(d))
                                                              for d in feito[k] if lt.mudou_no_tekla(d)][:6])
    print("um parafuso:", feito["parafusos"][:1])
    print("uma solda:", feito["soldas"][:1])
    novo, avisos = tekla_para_edificio(feito)
    for c in e.chapas_metalicas[:1] + [c for c in e.chapas_metalicas if not any(al.mesma_chapa(c, q) for q in novo.chapas_metalicas)][:3]:
        print("daqui:", c.descricao, c.posicao, c.origem, c.contorno, c.furos)
        print("  na volta:", [(q.descricao, q.posicao, q.origem, q.contorno, q.furos) for q in novo.chapas_metalicas if q.nome == c.nome])
        print("  no Tekla:", [{k: v for k, v in p.items() if k not in ("base", "linha")} for p in feito["pecas"] if p["nome"] == c.nome])
    print("chapas iguais na volta:", sum(any(al.mesma_chapa(c, q) for q in novo.chapas_metalicas) for c in e.chapas_metalicas), "de", len(e.chapas_metalicas))
    print("parafusos na volta:", Counter((p.diametro, p.classe, p.tipo) for p in novo.parafusos_metalicos for _q in p.lugares), avisos)


def main():
    e = edificio()
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo = ponte.catalogo()
    antes = {k: {p["guid"] for p in lido[k]} for k in ("pecas", "parafusos", "soldas")}
    print("normas de parafusos:", sorted({q["norma"] for q in catalogo["parafusos"]}))
    try:
        for _vez in (1, 2):
            envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
            envio.pop("malha")                                           # a do edifício que está no modelo fica
            t = time.perf_counter()
            feito = ponte.gravar(casar(envio, simples, lido))
            print(f"{time.perf_counter() - t:.1f} s", {k: feito[k] for k in ("criadas", "atualizadas", "ligacoes", "avisos")})
            lido = ponte.ler()
            comparar(e, lido, envio)
        print("atualizar:", planejar(e, meus(lido), catalogo).linhas)
        antes_v = {p["nome"]: p["volume"] for p in meus(lido)["pecas"] if p["tipo"].split(":")[0] in ("Viga", "Barra")}
        reto = edificio(com_ligacoes=False)                             # sem as ligações, as pontas e as mesas voltam inteiras
        envio, simples = edificio_para_tekla(reto, catalogo), edificio_para_tekla(reto)
        envio.pop("malha")
        feito = ponte.gravar(casar(envio, simples, lido))
        lido = ponte.ler()
        secao = {p["nome"]: p.get("volume") for p in envio["pecas"]}
        for p in meus(lido)["pecas"]:
            if p["nome"] in antes_v:
                print("sem as ligações:", p["nome"], "antes", round(antes_v[p["nome"]] / 1e3), "agora", round(p["volume"] / 1e3), "cm³; esperado", secao[p["nome"]] and
                      round(secao[p["nome"]] / 1e3), "comprimento", round(p["length"], 1), "cortes", len(p.get("cortes", ())), "caixa", p["minimo"], p["maximo"])
        print("avisos:", feito["avisos"])
    finally:
        if "--deixar" not in sys.argv:
            lido = ponte.ler()
            ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(MEU)]
            presas = [q["id"] for k in ("parafusos", "soldas") for q in lido[k] if q["id"] and not q["id"].startswith(MEU)]
            r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "ligacoes": presas, "apagar_sobras": True})
            depois = ponte.ler()
            print("tiradas:", r["apagadas"], r["ligacoes"], "o resto do modelo igual:", {k: {p["guid"] for p in depois[k]} == v for k, v in antes.items()})


if __name__ == "__main__":
    main()
