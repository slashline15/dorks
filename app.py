"""
DorkMaster - Flask Web Application
Advanced dorking system with modern web interface.
"""

from flask import Flask, render_template, request, jsonify
from engine import DorkEngine, SearchResult
import os
from pathlib import Path
from datetime import datetime

app = Flask(__name__)

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
Path(RESULTS_DIR).mkdir(exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json()

    query = data.get("query", "").strip()
    if not query:
        return jsonify({"error": "Query vazia"}), 400

    engines = data.get("engines", ["duckduckgo"])
    max_results = min(int(data.get("max_results", 20)), 100)
    delay_min = max(float(data.get("delay_min", 3)), 1)
    delay_max = max(float(data.get("delay_max", 7)), delay_min + 1)
    proxy = data.get("proxy", "").strip() or None
    auto_save = data.get("auto_save", True)

    engine = DorkEngine(
        delay_min=delay_min,
        delay_max=delay_max,
        max_results=max_results,
        proxy=proxy,
    )

    try:
        results = engine.search(query, engines=engines, max_results=max_results)

        saved_file = None
        if auto_save and results:
            saved_file = DorkEngine.save_markdown(query, results, RESULTS_DIR)

        return jsonify({
            "success": True,
            "query": query,
            "total": len(results),
            "results": [r.to_dict() for r in results],
            "saved_file": os.path.basename(saved_file) if saved_file else None,
            "engines_used": engines,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/export", methods=["POST"])
def api_export():
    data = request.get_json()
    query = data.get("query", "export_manual")
    results_data = data.get("results", [])

    results = [
        SearchResult(
            title=r.get("title", ""),
            url=r.get("url", ""),
            snippet=r.get("snippet", ""),
            engine=r.get("engine", "Unknown"),
        )
        for r in results_data
    ]

    if not results:
        return jsonify({"error": "Sem resultados para exportar"}), 400

    filepath = DorkEngine.save_markdown(query, results, RESULTS_DIR)

    return jsonify({
        "success": True,
        "filename": os.path.basename(filepath),
        "path": filepath,
    })


@app.route("/api/history", methods=["GET"])
def api_history():
    files = []
    if os.path.exists(RESULTS_DIR):
        for f in sorted(os.listdir(RESULTS_DIR), reverse=True):
            if f.endswith(".md"):
                filepath = os.path.join(RESULTS_DIR, f)
                stat = os.stat(filepath)
                files.append({
                    "filename": f,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M:%S"),
                })
    return jsonify({"files": files})


@app.route("/api/history/<filename>", methods=["GET"])
def api_history_file(filename):
    if not filename.endswith(".md"):
        return jsonify({"error": "Tipo invalido"}), 400

    safe = os.path.basename(filename)
    filepath = os.path.join(RESULTS_DIR, safe)

    if not os.path.exists(filepath):
        return jsonify({"error": "Arquivo nao encontrado"}), 404

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    return jsonify({"filename": safe, "content": content})


@app.route("/api/history/<filename>", methods=["DELETE"])
def api_history_delete(filename):
    safe = os.path.basename(filename)
    filepath = os.path.join(RESULTS_DIR, safe)

    if os.path.exists(filepath):
        os.remove(filepath)
        return jsonify({"success": True})

    return jsonify({"error": "Arquivo nao encontrado"}), 404


if __name__ == "__main__":
    print()
    print("=" * 55)
    print("   DorkMaster - Advanced Search System")
    print("   Interface: http://localhost:5000")
    print("=" * 55)
    print()
    app.run(debug=True, host="127.0.0.1", port=5000)
