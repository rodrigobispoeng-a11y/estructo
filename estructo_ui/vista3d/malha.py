"""Malha de triângulos e arestas dos prismas da `Cena3D`: o módulo foi para o domínio em 04/12/2026
(`estructo.geometria.malha3d`), para o viewer usar as mesmas malhas e arestas da vista 3D. Aqui só reexporta."""
from estructo.geometria.malha3d import *  # noqa: F401,F403
from estructo.geometria.malha3d import (  # noqa: F401
    _MALHAS, _MALHAS_MAX, _aberto, _aneis, _convexa, _malha_de_prismas, _peca, _quinas)
