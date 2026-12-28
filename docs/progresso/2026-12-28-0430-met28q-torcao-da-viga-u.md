## 28/12/2026 — MET.28q: torção na ponta da viga U sem depender do trecho modelado

- A viga U com chapa de topo ou soldada entrava na análise como um trecho em balanço, de ponta livre para empenar, e o bimomento na ligação crescia com o trecho. Agora o corte leva o resto da viga: uma mola no
  empenamento e o bimomento da barra comprida com torção constante (`Extremo.segue` e `Continuacao`, em `estructo/aco/ligacao_mef.py`; `mola_de_modo`, em `estructo/mef/ligadores.py`). D-4374.
- **Efeito:** na UPN 200 com 50 kN, a tração no parafuso vai de 39 para 50 % e a solda da alma, de 37 para 46 %; soldada na mesa do pilar, a solda vai de 33 para 69 %. O anterior era contra a segurança: recalcular as
  ligações de viga U com chapa de topo ou soldada já feitas. Chapa simples, viga I e tubo não mudam.
- Testes em `tests/test_torcao_da_viga_u_met28q.py`: bimomento na seção presa contra a·T calculado à mão, e a mesma ligação com 2 m de viga na malha. No teste do CYPE com a viga U, o corte passou a comparar-se com o
  trecho solto, que é o que ele modela; com a continuação, um parafuso fica 10,2 % acima dele, e a tolerância de 10 % não mudou.
- Revisor: cálculo, sinais e oráculos certos; reprovou um número da D-4374 (a = 0,50 m, e não 0,43), corrigido com os outros acertos de texto.
- Pendências: a viga I com torção tem o mesmo efeito, e a opção de viga travada na chapa de topo muda a tela (MET.28r).
