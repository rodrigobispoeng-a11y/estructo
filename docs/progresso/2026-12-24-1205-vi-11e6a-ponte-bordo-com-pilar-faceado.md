## 24/12/2026 — VI.11e6a: a ponte leva ao TQS o lado da laje com pilar faceado no meio

- **Defeito:** `_bordos_livres` (`estructo/tqs/ida.py`) tirava o lado inteiro da laje quando o meio dele caía na face de um pilar. Na laje lisa
  sem viga de borda, com um pilar faceado no meio do lado, a laje ia ao TQS sem o contorno fechado.
- **Correção:** o meio na face só vale para o bordo que cabe na face do pilar. O chanfro dentro do pilar e o lado que corre pela face continuam
  sem contorno (D-1178).
- **Conferido:** no TQS V26, com esse lado posto à mão no modelo da punção da laje lisa, a planta passou na extração gráfica.
- **Pendente:** a punção da laje lisa junto do bordo × TQS (VI.11e6), que espera a segunda rodada.
