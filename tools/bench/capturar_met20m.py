"""Capturas da MET.20m (aviso do chumbador que bate na armadura): python tools/bench/capturar_met20m.py <pasta>. Sem dados de obra: as fundações
dos testes, com o chumbador comprido demais."""
import sys

import capturar_met20l as base


def detalhes() -> dict:
    from test_placa_na_prancha_met20l import com_placas, desenhos
    return desenhos(com_placas(embutimento=580.0))


if __name__ == "__main__":
    base.detalhes, base.PREFIXO = detalhes, "MET.20m"
    base.main(sys.argv[1])
