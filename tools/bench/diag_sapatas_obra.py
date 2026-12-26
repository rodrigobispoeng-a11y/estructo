"""Diagnóstico das sapatas de uma obra do TQS no Estructo, sem a rodada inteira do `validar_obra` (VI.11c3c, 22/12/2026).

Importa a pasta do TQS como o `tools/validar_obra.py` (mesmos critérios), roda só os passos que as sapatas pedem
(fôrmas, grelhas, pórtico, pilares, fundações) e imprime, para cada sapata pedida, a área exigida da envoltória (`motor.envoltoria`,
«exigido», a que o placar compara) e, por combinação, a armadura inferior de cada direção: req, calc (flexão), mínima,
arranjo e as notas (flexão S1, 1/5 da maior, concentração do CEB-70, tirante das bielas). Achou a D-2439. Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/diag_sapatas_obra.py <pasta TQS> S5 S6 [--criterio nome=valor]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _valor(txt: str):
    if txt.lower() in ("sim", "true"):
        return True
    if txt.lower() in ("não", "nao", "false"):
        return False
    return float(txt)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("sapatas", nargs="+")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    ap.add_argument("--processos", type=int, default=1)
    a = ap.parse_args(argv)
    from pathlib import Path

    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo import criterios as cr
    from estructo import execucao_global as eg
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(a.pasta)
    lido = ep.ler_pasta(a.pasta)
    edificio, _av = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(a.pasta).name}",
                                fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    projeto = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=ep.criterios_do_tqs(lido, edificio))
    extra = dict(c.split("=", 1) for c in a.criterio)
    if extra:
        projeto.criterios = [c for c in projeto.criterios if c.chave not in extra]
        projeto.criterios += [Criterio(k, _valor(v) if cr.POR_CHAVE[k].tipo == "sim/não" else float(v), "edifício",
                                       edificio.id) for k, v in extra.items()]
    r = eg.executar(projeto, edificio, ("formas", "grelhas", "portico", "pilares", "fundacoes"), processos=a.processos)
    proc = r.sapatas
    if proc is None:
        print("sem sapatas")
        return 1
    pedidas = {n.upper() for n in a.sapatas}
    for s in proc.ordenadas():
        if s.nome.upper() not in pedidas:
            continue
        print(f"== {s.nome}: {s.erro or 'ok'}")
        motor = getattr(s.resultado, "motor", None) or {}
        exig = (motor.get("envoltoria") or {}).get("exigido") or {}
        for chave, v in sorted(exig.items()):
            print(f"  exigido {chave}: {v['req'] * 1e4:.4f} cm² ({v['combinacao']})")
        for r in (motor.get("analise") or {}).get("results") or []:
            det = r.get("design") or {}
            for chave, ai in sorted((det.get("armaduras") or {}).items()):
                if not chave.startswith("inferior"):
                    continue
                campos = {k: v for k, v in ai.items() if isinstance(v, (int, float, str)) and not isinstance(v, bool)}
                print(f"  {r.get('case')} {chave}: " + ", ".join(
                    f"{k}={v:.6g}" if isinstance(v, float) else f"{k}={v}" for k, v in campos.items()))
            for f in det.get("faixas") or []:
                print(f"  {r.get('case')} faixa {f.get('pilar')}: req_m={f.get('req_m')} largura={f.get('largura')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
