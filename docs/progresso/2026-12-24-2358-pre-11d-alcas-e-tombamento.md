## 24/12/2026 — PRE.11d: a posição das alças e o tombamento lateral da viga pré-moldada

- **Posição:** campo «Alça até a ponta» na viga e critério para a posição que iguala os momentos. Sem eles, 20 % do comprimento, como antes.
- **Na largura:** a alça fica em cima do centro de gravidade da peça. Muda a planta e a vista 3D das seções sem simetria, com a cota.
- **Tombamento:** segurança pelo método de Mast, no lugar do aviso genérico da peça esbelta no içamento. Quando não atende, o aviso diz a distância que atende.
- **Memória:** a seção «alças e içamento» de cada peça, com os momentos, a flecha lateral e a segurança.
- **Testes:** `tests/test_viga_alcas_pre11d.py`, com o exemplo do artigo de Mast (viga PCI BT-72), a flecha lateral integrada e contas à mão.
- **Capturas:** `pre-11d-alcas.png`, `pre-11d-memoria.png` e `pre-11d-painel.png`, em `docs/capturas/` (`tools/bench/capturar_pre11d.py`).
- **Dúvidas:** D-2970; próxima D-2971.
- **Revisão:** reprovada na 1ª rodada: alça longe das pontas saía dispensada, porque a dispensa olhava só o vão entre elas. Corrigido, com teste. Dela saíram também a flexão
  lateral da seção sem simetria, a conta à mão da inclinação máxima e a recusa ao unir vigas com alças em distâncias diferentes.
- **Pendências:** a alça em si (bitola e ancoragem) é da PRE.23; a peça apoiada na montagem segue só com os limites da norma.
