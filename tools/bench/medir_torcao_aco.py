"""D-4240 e D-4166: a torção do pórtico nas peças dos galpões de exemplo: quem ganha a linha, quem deixa de passar e quanto tempo a conta toma.

Uso: python tools/bench/medir_torcao_aco.py [capturar_met21b capturar_as4b ...]"""
import importlib
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]

from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import pilares_do_modelo as pdm


def medir(nome: str) -> None:
    x = importlib.import_module(nome).galpao()
    p, e = x[:2] if isinstance(x, tuple) else (x, x.edificios[0])
    portico = pdm.portico_resolvido(p, e)
    v = ve.Verificador(p, e, portico)
    t0 = time.perf_counter()
    com = [v.peca(k) for k in range(len(v.pecas))]
    t1 = time.perf_counter()
    v._torcao = v.torcao = lambda *_: None  # noqa: SLF001
    sem = [v.peca(k) for k in range(len(v.pecas))]
    t2 = time.perf_counter()
    linhas = [(a, b, q) for a, b in zip(com, sem, strict=True) for q in a.verificacoes if q.nome == ve.TORCAO]
    print(f"{nome}: {len(com)} peças, {len(linhas)} com torção, {sum(b.ok and not a.ok for a, b in zip(com, sem, strict=True))} deixam de passar; {t1 - t0:.1f} s, sem ela {t2 - t1:.1f} s")
    for a, b, q in sorted(linhas, key=lambda x: -x[2].aproveitamento)[:12]:
        d = {s.simbolo: s.valor for s in q.passos}
        print(f"  {a.nome:28s} {a.perfil:28s} {b.aproveitamento or 0:6.2f} -> {a.aproveitamento:6.2f}  T {d.get('TSd', d.get('T de Saint-Venant', 0.0) + d.get('T do empenamento', 0.0)):.3f} kN·m  torção {q.aproveitamento:.2f} em x = {q.x:.2f} m  {'; '.join(t for t in a.avisos if 'orção' in t or 'giro' in t)[:110]}")


if __name__ == "__main__":
    for nome in sys.argv[1:] or ("capturar_met21b", "capturar_as4a", "capturar_as4b"):
        medir(nome)
