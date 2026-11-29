"""P.6d4 [validação]: grava o oráculo do caso comparativo da punção, rodando o CalcPunc ORIGINAL (o app).

Uso: python -m tools.puncao.comparativo_calcpunc <pasta do repositório calcpunc>

Cada caso é digitado duas vezes, de forma independente: na calculadora isolada do Estructo (`puncao.calculadora`,
m e kN) e no CalcPunc como o engenheiro faria (`projeto.novo_pilar` com as mudanças, cm e tf; altura útil «pelo
cobrimento e pelas bitolas», a regra do app, e não a do Estructo). Os casos do modelo (laje lisa 3 × 3 de
`tests/test_puncao_do_modelo.caso`) mandam ao app a `Entrada` que o modelo do Estructo montou. O app roda num processo
à parte (`tools/puncao/rodar_calcpunc.py`, só lê o repositório do app) e o que ele devolve é gravado sem mudança em
`tests/dados/puncao_calcpunc/calcpunc.json.gz` (entrada, resultado, memorial em texto, detalhamento) e
`tests/dados/puncao_calcpunc/<caso>.dxf.gz` (o DXF do app), comprimidos (gzip sem data, o mesmo arquivo a cada vez). Esses arquivos são o oráculo de
`tests/test_puncao_comparativo_calcpunc.py` e nunca se ajustam para o Estructo passar.
"""
from __future__ import annotations

import gzip
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "tests" / "dados" / "puncao_calcpunc"

# a laje dos casos da calculadora: h 20, c 2,5, fck 30, ρ 0,5 % digitado, negativo Ø12,5 (camada externa em x)
LAJE_ESTRUCTO = dict(h_laje=0.20, cobrimento=0.025, fck=30.0, rho_x=0.5, rho_y=0.5, phi_flexao=12.5, phi=8.0)
LAJE_APP = dict(h=20.0, fck=30.0, modo_d="cobrimento", cobrimento=2.5, camada_externa="x", neg_x_phi=12.5,
                neg_x_s=15.0, neg_y_phi=12.5, neg_y_s=15.0, rho_digitado=True, rho_x=0.5, rho_y=0.5,
                pos_x_phi=None, pos_x_s=None, pos_y_phi=None, pos_y_s=None)
CRIT_APP = dict(kn_por_tf=10.0, gama_f=1.4, fyk=500.0, rho_das_barras=False)
ESTILO = {"Estribos fechados": ("estribo", "fechado"), "Pente": ("estribo", "pente"),
          "Conectores tipo stud": ("stud", "fechado")}


def _calc(id_, descricao, estructo: dict, app: dict, armadura="Estribos fechados", carregamentos=()):
    """Um caso da calculadora: `estructo` (DadosPuncaoIsolada, m) e `app` (pilar do CalcPunc, cm). Carregamentos em
    (F kN, M na direção x kN·m, M na direção y kN·m) no Estructo; no app (Fk tf, Mxk tf·m, Myk tf·m): Mxk é o momento
    de eixo x, que leva a força na direção y (F·ey), e Myk o de eixo y (F·ex)."""
    tipo, estilo = ESTILO[armadura]
    est = dict(LAJE_ESTRUCTO, armadura=armadura, **estructo)
    est["carregamentos"] = [dict(nome=f"C{i + 1}", f=f, m_dir_x=mx, m_dir_y=my)
                            for i, (f, mx, my) in enumerate(carregamentos)]
    pilar = dict(app)
    pilar["laje"] = dict(LAJE_APP, **pilar.get("laje", {}))
    pilar["puncao"] = {"tipo": tipo, "phi": 8.0}
    pilar["carregamentos"] = [[f"C{i + 1}", f / 10.0, my / 10.0, mx / 10.0]
                              for i, (f, mx, my) in enumerate(carregamentos)]
    return {"id": id_, "descricao": descricao, "estructo": est,
            "app": {"id": id_, "pilar": pilar, "criterios": dict(CRIT_APP, detalhe_estribo=estilo)}}


CASOS_CALCULADORA = [
    _calc("C1-interno-fechado", "Pilar interno 40 × 40, estribos fechados",
          dict(b=0.40, h=0.40), dict(b=40.0, h=40.0), carregamentos=[(600.0, 20.0, 10.0)]),
    _calc("C2-borda-fechado", "Pilar de borda 50 × 20 (borda livre em cima), estribos fechados",
          dict(b=0.50, h=0.20, posicao="borda_superior"), dict(b=50.0, h=20.0, posicao="borda_superior"),
          carregamentos=[(380.0, 12.0, 25.0)]),
    _calc("C3-canto-fechado", "Pilar de canto 30 × 30 (bordas em cima e à esquerda), estribos fechados",
          dict(b=0.30, h=0.30, posicao="canto_sup_esq"), dict(b=30.0, h=30.0, posicao="canto_sup_esq"),
          carregamentos=[(220.0, 8.0, 6.0)]),
    _calc("C4-interno-pente", "Pilar interno 40 × 40, pente",
          dict(b=0.40, h=0.40), dict(b=40.0, h=40.0), armadura="Pente", carregamentos=[(600.0, 20.0, 10.0)]),
    _calc("C5-interno-stud", "Pilar interno 40 × 40, conectores tipo stud",
          dict(b=0.40, h=0.40), dict(b=40.0, h=40.0), armadura="Conectores tipo stud",
          carregamentos=[(600.0, 20.0, 10.0)]),
    _calc("C6-L-interno", "Pilar em L 60 × 60, abas de 20, reentrância NE, estribos fechados",
          dict(b=0.60, h=0.60, tx=0.20, ty=0.20, orientacao="NE"),
          dict(secao="L", b=60.0, h=60.0, tx=20.0, ty=20.0, orientacao="NE"), carregamentos=[(700.0, 15.0, 15.0)]),
    _calc("C7-circular", "Pilar circular Ø50 interno, estribos fechados",
          dict(diametro=0.50), dict(secao="circular", diametro=50.0), carregamentos=[(650.0, 10.0, 10.0)]),
    _calc("C8-abertura", "Pilar interno 40 × 40 com abertura 30 × 20 a 55 cm do centro em x, estribos fechados",
          dict(b=0.40, h=0.40, furos=[(0.55, 0.0, 0.30, 0.20)]), dict(b=40.0, h=40.0, furos=[[30.0, 20.0, 55.0, 0.0]]),
          carregamentos=[(550.0, 15.0, 10.0)]),
    _calc("C9-colapso", "Pilar interno 40 × 40 com a positiva Ø10 c/15 (colapso progressivo, 19.5.4), estribos fechados",
          dict(b=0.40, h=0.40, pos_phi=10.0, pos_s=0.15),
          dict(b=40.0, h=40.0, laje=dict(pos_x_phi=10.0, pos_x_s=15.0, pos_y_phi=10.0, pos_y_s=15.0)),
          carregamentos=[(600.0, 20.0, 10.0)]),
]

# a laje lisa 3 × 3 com 3 kN/m² de `test_puncao_do_modelo.caso` (fixtures de `test_puncao_desenho`)
CASOS_MODELO = [("M1-modelo-P5", "Modelo: laje lisa 3 × 3, pilar central P5 (40 × 30)", "P5"),
                ("M2-modelo-P2", "Modelo: laje lisa 3 × 3, pilar de borda P2", "P2"),
                ("M3-modelo-P1", "Modelo: laje lisa 3 × 3, pilar de canto P1", "P1")]
CARGA_MODELO = 3.0


def casos_do_modelo() -> list[dict]:
    sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
    from estructo.puncao import comparativo_calcpunc as cc
    from estructo.puncao import do_modelo as dm
    from test_puncao_do_modelo import caso
    proj, ed, tipo = caso(carga=CARGA_MODELO)
    res, _ = dm.processar_pavimento(proj, ed, tipo.id)
    por_nome = {r.nome: r for r in res}
    saida = []
    for id_, descricao, nome in CASOS_MODELO:
        pp = por_nome[nome]
        saida.append({"id": id_, "descricao": descricao, "modelo": {"carga": CARGA_MODELO, "pilar": nome,
                                                                      "posicao": pp.posicao},
                      "app": {"id": id_, "entrada": cc.para_json(pp.entrada)}})
    return saida


def _gz(caminho: Path, texto: str) -> None:
    caminho.write_bytes(gzip.compress(texto.encode("utf-8"), mtime=0))


def main(pasta_calcpunc: str) -> None:
    casos = CASOS_CALCULADORA + casos_do_modelo()
    rodar = RAIZ / "tools" / "puncao" / "rodar_calcpunc.py"
    saida = subprocess.run([sys.executable, "-I", str(rodar), str(Path(pasta_calcpunc).resolve())],
                           input=json.dumps([c["app"] for c in casos]), capture_output=True, text=True, check=False)
    if saida.returncode:
        raise SystemExit(saida.stderr)
    do_app = json.loads(saida.stdout)
    commit = subprocess.run(["git", "-C", pasta_calcpunc, "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True, check=True).stdout.strip()
    DADOS.mkdir(parents=True, exist_ok=True)
    gravar = {"origem": f"calcpunc {commit}", "escala": 25, "casos": []}
    for c in casos:
        r = do_app[c["id"]]
        _gz(DADOS / f"{c['id']}.dxf.gz", r.pop("dxf"))
        gravar["casos"].append({k: v for k, v in c.items() if k != "app"} | {"calcpunc": r})
    _gz(DADOS / "calcpunc.json.gz", json.dumps(gravar, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(casos)} casos gravados em {DADOS} (calcpunc {commit})")


if __name__ == "__main__":
    main(sys.argv[1])
