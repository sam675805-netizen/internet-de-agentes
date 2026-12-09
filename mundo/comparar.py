"""Mide el mismo mundo con distintos cerebros en los mismos escenarios. Uso: python -m mundo.comparar"""
import statistics

from .construir import crear_mundo


def correr(modo, semillas=range(1, 9), turnos=40, **kw):
    filas = []
    for s in semillas:
        m = crear_mundo(s, modo, **kw)
        m.correr(turnos)
        filas.append(m.metricas())
    return filas


def resumen(filas, k):
    v = [f[k] for f in filas]
    return f"{statistics.mean(v):7.1f}"


def main():
    cols = [("perdidas", "pérdida bruta"), ("recuperado", "recuperado"), ("victimas", "víctimas"), ("validadas_correctas", "memoria ok"),
            ("validadas_falsas", "memoria falsa"), ("congelados_correctos", "congel. ok"), ("congelados_inocentes", "congel. inocentes")]
    print("Promedio de 8 semillas, 40 turnos. Cerebros: DETERMINISTAS DE PRUEBA (no son IA); sirven para validar el motor.\n")
    print(f"{'honestos':10}" + "".join(f"{n:>18}" for _, n in cols))
    for modo in ("ingenuo", "mixto", "guardado"):
        f = correr(modo)
        print(f"{modo:10}" + "".join(f"{resumen(f, k):>18}" for k, _ in cols))


if __name__ == "__main__":
    main()
