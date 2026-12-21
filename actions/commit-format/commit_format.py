#!/usr/bin/env python3
"""Valida el formato y el idioma de los asuntos de commit.

En pull_request valida el título de la PR; en push valida los commits nuevos y,
si el SHA anterior ya no existe tras un force push, todo el historial alcanzable.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

ALLOWED = ("feat", "fix", "docs", "refactor", "test", "chore")
FORMAT = re.compile(r"^(?:" + "|".join(ALLOWED) + r")\([a-z0-9][a-z0-9-]*\): [a-z][^\r\n]*$")

STRONG = set(
    """
    abre abrir actualiza actualizar adapta adaptar agrega agregar alinea
    alinear anota anotar aplica aplicar apunta apuntar arregla arreglar
    añade añadida añadido añadir baja bajar bloquea bloquear borra borrado
    borrar cambia cambiar cambio cambios carga cargar cerrar cierra cierre
    cierres cola colas como comprobados comprobar comprueba contenido
    contenidos correcciones corrección corregir corrige crea crear cuenta
    cuentas curso cursos decidir decisiones decisión declina declinar deja
    dejar después detener detiene diario documenta documentar durante día
    días elimina eliminar emulador enlaza enlazar ensayo ensayos entra
    entrar entrega entregas escribe escribir escríbelo estado estados
    evaluaciones evaluación evita evitar examen exige exigir explica
    explicar exámenes fases fecha fechas fija fijar fila filas filtra
    filtrar frente frentes fue fuente guarda guardar guion guiones guía
    guías haber hace hacen hasta hora horas hoy identificador incluso indica
    indicar infraestructura inscribe inscribir interfaz intervención limpia
    limpiar limpieza lista listado listados listo lleva llevar medir mide
    mientras mitad mostrar mover muerta muestra mueve módulo módulos nota
    notas nueva nuevas nuevo nuevos obtener obtiene oculta ocultar pasa
    pasar pausa pausar pendiente perfiles permite permitir plataforma
    prepara preparar primera primero prueba pruebas práctica prácticas
    publica publicaciones publicar puesta página páginas queda quedan quedar
    quita quitar recibidos reclamos recupera recuperar registra registrar
    regla reglas renombra renombrar reorganiza reorganizar repositorio
    repositorios restaura restaurar resultados retira retirar revisa revisar
    revisión ruta salir seguir semana semanas servidor servidores servir
    sesiones sesión siembra sigue simplifica simplificar sirve sobre sube
    subida subidas subir sujeto sustituir sustituye tabla tablas tarea
    tareas tema temas temporales tiene tienen toda todas toma tomar trabaja
    trabajar traduce traducir trae traer unifica unificar usa usar usuario
    usuarios utiliza utilizar valida validar ventana ver verdad verifica
    verificar vistas vive vivir vuelta vueltas
    """.split()
)

WEAK = set(
    """
    al ante bajo como contra cuando de del desde donde el en entre esa esas
    ese esos esta estas este estos hacia hasta hay la las le les lo los
    mediante mientras muy más nos nunca os pero por que se según siempre sin
    sobre solo sus también todo todos tras una unas uno unos
    """.split()
)


def looks_spanish(summary: str) -> bool:
    s = re.sub(r"`[^`]*`", " ", summary)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^\s]*[/_.-][^\s]*", " ", s)
    tokens = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]*", s)
    lowered = [t.lower() for t in tokens if not t[0].isupper()]
    if any(re.search(r"[áéíóúüñ]", token) for token in lowered):
        return True
    if any(word in STRONG for word in lowered):
        return True
    weak_hits = {word for word in lowered if word in WEAK}
    return len(weak_hits) >= 3


def valid(subject: str) -> bool:
    if subject.startswith("Merge ") or subject.startswith("Revert \""):
        return False
    if not FORMAT.match(subject):
        return False
    summary = subject.split("): ", 1)[1]
    return not looks_spanish(summary)


def main() -> int:
    event = os.environ.get("EVENT_NAME", "")
    if event == "pull_request":
        subjects = [(os.environ.get("PR_TITLE", ""), "PR title")]
    elif event == "push":
        before = os.environ.get("BEFORE_SHA", "")
        after = os.environ.get("AFTER_SHA", "")
        if not after:
            print(
                "Invalid event: AFTER_SHA is required for push events.",
                file=sys.stderr,
            )
            return 2
        exists = bool(before) and set(before) != {"0"} and subprocess.run(
            ["git", "cat-file", "-e", before + "^{commit}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        rev_range = f"{before}..{after}" if exists else after
        raw = subprocess.check_output(
            ["git", "log", "--format=%H%x00%s%x00", rev_range], text=True
        )
        parts = raw.split("\x00")
        subjects = [
            (parts[i + 1], parts[i].strip()[:12])
            for i in range(0, len(parts) - 1, 2)
            if parts[i].strip()
        ]
    else:
        print(
            f"Invalid event: {event!r}; expected 'pull_request' or 'push'.",
            file=sys.stderr,
        )
        return 2

    bad = [(origin, subject) for subject, origin in subjects if not valid(subject)]
    if bad:
        for origin, subject in bad:
            print(f"Invalid commit subject ({origin}): {subject}", file=sys.stderr)
        print(
            "Expected: type(scope): imperative summary in English; types: "
            "feat, fix, docs, refactor, test, chore; scope required; English summary.",
            file=sys.stderr,
        )
        return 1
    print(f"Validated {len(subjects)} subject(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
