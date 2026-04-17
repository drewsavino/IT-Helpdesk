"""All route handlers for the IT Helpdesk web UI.

Each section maps to a module in the core library.  Routes follow the
redirect-after-POST pattern to prevent duplicate form submissions.
"""

from __future__ import annotations

from flask import Flask, flash, redirect, render_template, request, url_for


def register(app: Flask) -> None:
    """Attach all routes to the app."""

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    @app.route("/")
    def dashboard():
        from it_helpdesk import users, kb
        from it_helpdesk.db import init_db
        import socket

        init_db()
        kb.seed_if_empty()

        all_users = users.list_users()
        active = sum(1 for u in all_users if u["status"] == "active")
        articles = kb.list_articles()

        stats = {
            "total_users": len(all_users),
            "active_users": active,
            "disabled_users": len(all_users) - active,
            "kb_articles": len(articles),
            "hostname": socket.gethostname(),
        }
        return render_template("dashboard.html", stats=stats)

    # ------------------------------------------------------------------
    # System Info
    # ------------------------------------------------------------------

    @app.route("/system-info")
    def system_info():
        from it_helpdesk import system_info as si
        data = si.collect()
        return render_template("system_info.html", data=data)

    # ------------------------------------------------------------------
    # Ticket Classifier
    # ------------------------------------------------------------------

    @app.route("/ticket", methods=["GET", "POST"])
    def ticket():
        result = None
        kb_articles = []
        description = ""

        if request.method == "POST":
            from it_helpdesk import ticket_classifier, kb
            description = request.form.get("description", "").strip()
            try:
                result = ticket_classifier.classify(description)
                kb_articles = kb.suggest(result.category, result.matched_keywords)
            except ValueError as exc:
                flash(str(exc), "error")

        return render_template(
            "ticket.html",
            result=result,
            kb_articles=kb_articles,
            description=description,
        )

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------

    @app.route("/users")
    def users_list():
        from it_helpdesk import users
        query = request.args.get("q", "").strip()
        dept = request.args.get("dept", "").strip()

        if query:
            rows = users.search_users(query)
        elif dept:
            rows = users.list_users(department=dept)
        else:
            rows = users.list_users()

        all_users = users.list_users()
        departments = sorted({u["department"] for u in all_users if u["department"]})

        return render_template(
            "users.html",
            users=rows,
            query=query,
            dept=dept,
            departments=departments,
        )

    @app.route("/users/create", methods=["GET", "POST"])
    def users_create():
        if request.method == "POST":
            from it_helpdesk import users
            username = request.form.get("username", "").strip()
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            dept = request.form.get("dept", "").strip()
            try:
                users.create_user(username, name, email, dept)
                flash(f"User '{username}' created successfully.", "success")
                return redirect(url_for("users_list"))
            except ValueError as exc:
                flash(str(exc), "error")

        return render_template("users_create.html")

    @app.route("/users/<username>/disable", methods=["POST"])
    def users_disable(username: str):
        from it_helpdesk import users
        try:
            users.disable_user(username)
            flash(f"User '{username}' has been disabled.", "warning")
        except KeyError as exc:
            flash(str(exc), "error")
        return redirect(url_for("users_list"))

    @app.route("/users/<username>/reset-password", methods=["POST"])
    def users_reset(username: str):
        from it_helpdesk import users
        try:
            pw = users.reset_password(username)
            flash(f"New password for {username}: {pw}  (not stored — share securely)", "success")
        except KeyError as exc:
            flash(str(exc), "error")
        return redirect(url_for("users_list"))

    # ------------------------------------------------------------------
    # Knowledge Base
    # ------------------------------------------------------------------

    @app.route("/kb")
    def kb_list():
        from it_helpdesk import kb
        kb.seed_if_empty()
        query = request.args.get("q", "").strip()
        tag = request.args.get("tag", "").strip()

        if query or tag:
            articles = kb.search_articles(query or "", tag or None)
        else:
            articles = kb.list_articles()

        # Collect unique tags for filter chips
        all_articles = kb.list_articles()
        all_tags = sorted({
            t.strip()
            for a in all_articles
            for t in a["tags"].split(",")
            if t.strip()
        })

        return render_template(
            "kb.html",
            articles=articles,
            query=query,
            tag=tag,
            all_tags=all_tags,
        )

    @app.route("/kb/add", methods=["GET", "POST"])
    def kb_add():
        if request.method == "POST":
            from it_helpdesk import kb
            title = request.form.get("title", "").strip()
            tags = request.form.get("tags", "").strip()
            body = request.form.get("body", "").strip()
            try:
                art = kb.add_article(title, tags, body)
                flash(f"Article '{title}' added (#{art['id']}).", "success")
                return redirect(url_for("kb_view", article_id=art["id"]))
            except ValueError as exc:
                flash(str(exc), "error")

        return render_template("kb_edit.html", article=None, action="Add")

    @app.route("/kb/<int:article_id>")
    def kb_view(article_id: int):
        from it_helpdesk import kb
        try:
            art = kb.get_article(article_id)
        except KeyError:
            flash(f"Article #{article_id} not found.", "error")
            return redirect(url_for("kb_list"))
        return render_template("kb_article.html", article=art)

    @app.route("/kb/<int:article_id>/edit", methods=["GET", "POST"])
    def kb_edit(article_id: int):
        from it_helpdesk import kb
        try:
            art = kb.get_article(article_id)
        except KeyError:
            flash(f"Article #{article_id} not found.", "error")
            return redirect(url_for("kb_list"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            tags = request.form.get("tags", "").strip()
            body = request.form.get("body", "").strip()
            try:
                kb.update_article(article_id, title=title, tags=tags, body=body)
                flash("Article updated.", "success")
                return redirect(url_for("kb_view", article_id=article_id))
            except (KeyError, ValueError) as exc:
                flash(str(exc), "error")

        return render_template("kb_edit.html", article=art, action="Edit")

    @app.route("/kb/<int:article_id>/delete", methods=["POST"])
    def kb_delete(article_id: int):
        from it_helpdesk import kb
        try:
            kb.delete_article(article_id)
            flash(f"Article #{article_id} deleted.", "warning")
        except KeyError as exc:
            flash(str(exc), "error")
        return redirect(url_for("kb_list"))

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    @app.route("/diag", methods=["GET", "POST"])
    def diag():
        result = None
        diag_type = None
        form_data = {}

        if request.method == "POST":
            from it_helpdesk import diagnostics
            diag_type = request.form.get("type")
            form_data["type"] = diag_type

            try:
                if diag_type == "ping":
                    host = request.form.get("host", "").strip()
                    count = int(request.form.get("count", 4))
                    form_data.update(host=host, count=count)
                    if not host:
                        raise ValueError("Host is required.")
                    result = diagnostics.ping_host(host, count)

                elif diag_type == "dns":
                    hostname = request.form.get("hostname", "").strip()
                    form_data["hostname"] = hostname
                    if not hostname:
                        raise ValueError("Hostname is required.")
                    result = diagnostics.resolve_dns(hostname)

                elif diag_type == "port":
                    host = request.form.get("host", "").strip()
                    port = int(request.form.get("port", 0))
                    timeout = int(request.form.get("timeout", 5))
                    form_data.update(host=host, port=port, timeout=timeout)
                    if not host:
                        raise ValueError("Host is required.")
                    result = diagnostics.check_port(host, port, timeout)

            except ValueError as exc:
                flash(str(exc), "error")

        return render_template(
            "diag.html",
            result=result,
            diag_type=diag_type,
            form_data=form_data,
        )
