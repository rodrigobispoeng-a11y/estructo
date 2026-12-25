"""Textos do detalhe das vigas cruzados pelas linhas das faces dos apoios, numa obra já processada (CAL.22, 25/12/2026).

    faces_sobre_textos_vigas.py <raiz> <estado.pkl> <saida.json>
    faces_sobre_textos_vigas.py --comparar <antes.json> <depois.json>

`estado.pkl`: pickle de (projeto, edifício, resultado de `execucao_global.executar`). Para comparar duas versões, rodar com
cada raiz e depois `--comparar`: vigas em que mudam as linhas das faces, vigas em que muda o resto do desenho e os textos
cruzados em cada uma."""
import hashlib
import json
import pickle
import sys


def comparar(antes: str, depois: str) -> None:
    a, d = ({tuple(k.split("|")): v for k, v in json.load(open(f, encoding="utf-8")).items()} for f in (antes, depois))
    for campo in ("faces", "resto"):
        print(f"{campo} muda:", [k[1] for k in a if a[k].get(campo) != d.get(k, {}).get(campo)])
    for nome, x in (("antes", a), ("depois", d)):
        print(nome, {k[1]: v["cruzados"] for k, v in x.items() if v.get("cruzados")})


def medir(raiz: str, estado: str, saida: str) -> None:
    sys.path.insert(0, raiz)
    sys.setrecursionlimit(100000)
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import colisao_textos as ct
    from estructo.desenho import fonte_romans as fr
    from estructo.vigas import armacao as am
    from estructo.vigas import processamento as vpr
    with open(estado, "rb") as f:
        pj, ed, r = pickle.load(f)
    vigas = {v.id: v for p in ed.pavimentos for v in getattr(p, "vigas", [])}

    def assinatura(objetos):
        dados = [(o.nivel, o.primitiva, o.ferro and (o.ferro.pontos, o.ferro.bitola, o.ferro.quantidade),
                  o.anotacao and (o.anotacao.texto, o.anotacao.pontos, o.anotacao.altura_texto)) for o in objetos]
        return hashlib.md5(repr(sorted(map(repr, dados))).encode()).hexdigest()

    out = {}
    for pid, pg in r.vigas.items():
        for vid, vp in pg.vigas.items():
            res = vp.dimensionamento
            if res is None:
                continue
            try:
                doc = vd.documento(res, am.armar_viga(res, vpr.parametros_armacao(pj, ed, vigas[vid])), vp.nome)
            except Exception as e:                       # a viga que não arma não tem desenho: fica registrada
                out[f"{pid}|{vp.nome}"] = {"erro": str(e)}
                continue
            faces = [o.primitiva.pontos for o in doc.objetos if o.nivel == vd.N_FACES]
            cruzados = []
            for texto, ret in ct.textos_e_linhas(doc, largura=fr.largura_do_texto)[0]:
                q = ct._encolher(ret, 0.00005 * vd.E)
                if any(ct._cruza(a, b, q[i], q[(i + 1) % 4]) for a, b in faces for i in range(4)):
                    cruzados.append(texto)
            out[f"{pid}|{vp.nome}"] = {
                "cruzados": cruzados, "faces": assinatura(o for o in doc.objetos if o.nivel == vd.N_FACES),
                "resto": assinatura(o for o in doc.objetos if o.nivel != vd.N_FACES)}
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(len(out), "vigas;", sum(len(v.get("cruzados", [])) for v in out.values()), "textos cruzados;",
          sum("erro" in v for v in out.values()), "sem desenho")


if __name__ == "__main__":
    if sys.argv[1] == "--comparar":
        comparar(*sys.argv[2:4])
    else:
        medir(*sys.argv[1:4])
