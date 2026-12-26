"""Lo que se hace con el ratón y el teclado en la forma de onda y en el piano roll."""

from pantalla import Pagina


def situar(pagina: Pagina, segundos: float) -> None:
    """Pone el cursor en ese instante, de 10 en 10 ms, como quien amplía y usa las flechas."""
    marco = "document.querySelector('.marco')"
    x, y, ancho, desde, total = pagina.evaluar(f"""(() => {{
      {marco}.scrollIntoView({{ block: "center" }});
      const r = {marco}.getBoundingClientRect();
      return [r.x, r.y + r.height / 2, r.width, 0, Number({marco}.ariaValueMax)];
    }})()""")
    raton = {"x": x + ancho * segundos / total, "y": y, "button": "left", "clickCount": 1}
    pagina.pedir("Input.dispatchMouseEvent", type="mousePressed", **raton)
    pagina.pedir("Input.dispatchMouseEvent", type="mouseReleased", **raton)
    aqui = f"Number({marco}.ariaValueNow)"
    pagina.esperar(f"Math.abs({aqui} - {segundos}) < {2 * total / ancho + 0.01}")
    pasos = round((segundos - pagina.evaluar(aqui)) / 0.01)
    pagina.teclear("ArrowRight" if pasos > 0 else "ArrowLeft", abs(pasos))
    pagina.esperar(f"Math.abs({aqui} - {segundos}) < 0.0061")


def escribir_tempo(pagina: Pagina, tempo: str) -> None:
    pagina.escribir("Pulsos por minuto", tempo)


def esperar_piano_roll(pagina: Pagina) -> None:
    """Hasta que está dibujado: antes, un lienzo mide 150 píxeles de alto."""
    pagina.esperar("document.querySelector('.piano-roll canvas')?.height > 300")


def punto_del_piano_roll(pagina: Pagina, segundos: float, midi: int) -> dict[str, float]:
    """Con la vista del principio: los 10 primeros segundos y Mi5 en la fila de arriba."""
    x, y, ancho = pagina.evaluar("""(() => {
      const marco = document.querySelector(".piano-roll");
      marco.scrollIntoView({ block: "center" });
      const r = marco.getBoundingClientRect();
      return [r.x, r.y, r.width];
    })()""")
    return {"x": x + 56 + segundos / 10 * (ancho - 56), "y": y + 40 + (76 - midi) * 18 + 9}


def arrastrar(
    pagina: Pagina,
    desde: dict[str, float],
    hasta: dict[str, float],
    boton: str = "left",
    con: int = 0,
) -> None:
    comun = {"button": boton, "clickCount": 1, "modifiers": con}
    pagina.pedir("Input.dispatchMouseEvent", type="mousePressed", **desde, **comun)
    if hasta != desde:
        pagina.pedir("Input.dispatchMouseEvent", type="mouseMoved", buttons=1, **hasta, **comun)
    pagina.pedir("Input.dispatchMouseEvent", type="mouseReleased", **hasta, **comun)


def pulsar_nota(pagina: Pagina, segundos: float, midi: int, **opciones: str | int) -> None:
    punto = punto_del_piano_roll(pagina, segundos, midi)
    arrastrar(pagina, punto, punto, **opciones)
