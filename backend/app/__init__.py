from flask import Flask, jsonify
from flask_cors import CORS

from app.config import Config
from app.extensions import db, migrate, jwt
import time


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"]
            }
        }
    )

    # Import models so SQLAlchemy and Alembic discover them.
    from app.models import (
        Business, User, BusinessMember, TokenBlocklist, Customer,
        ServiceJob, ServiceJobStatusHistory, BusinessServiceCategory,
        BusinessCustomFieldDefinition, ServiceJobCustomFieldValue,
        TechnicianSkill, ServiceJobVisitHistory, TechnicianInvitation,
        EmailVerification, AutomationActionItem, ServiceJobCostEntry,
        TechnicianExpenseSubmission, CustomerMessageTemplate,
        CustomerCommunicationLog, ServiceReminder,
        NotificationPreference, ExpoPushToken,
    )

    # Import blueprints.
    from app.routes.health import health_bp
    from app.routes.auth import auth_bp
    from app.routes.customers import customers_bp
    from app.routes.service_jobs import service_jobs_bp
    from app.routes.technicians import technicians_bp
    from app.routes.service_configuration import service_configuration_bp
    from app.routes.technician_dashboard import technician_dashboard_bp
    from app.routes.service_job_assignment import service_job_assignment_bp
    from app.routes.business_settings import business_settings_bp
    from app.routes.service_job_visits import service_job_visits_bp
    from app.routes.technician_visits import technician_visits_bp
    from app.routes.technician_invitations import technician_invitations_bp
    from app.routes.automations import automations_bp
    from app.routes.automation_inbox import automation_inbox_bp
    from app.routes.job_checklists import job_checklists_bp
    from app.routes.job_costing import job_costing_bp
    from app.routes.technician_expenses import technician_expenses_bp
    from app.routes.inventory import inventory_bp
    from app.routes.inventory_stock_requests import inventory_stock_requests_bp
    from app.routes.inventory_dashboard import inventory_dashboard_bp
    from app.routes.customer_communications import customer_communications_bp
    from app.routes.business_assistant import business_assistant_bp
    from app.routes.service_reminders import service_reminders_bp
    from app.routes.notification_center import notification_center_bp
    from app.routes.notification_preferences import notification_preferences_bp
    from app.routes.business_analytics import business_analytics_bp
    from app.routes.job_profitability_analytics import job_profitability_bp
    from app.routes.technician_performance import technician_performance_bp
    from app.routes.customer_analytics import customer_analytics_bp

    # Register blueprints exactly once.
    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(customers_bp, url_prefix="/api/v1/customers")
    app.register_blueprint(service_jobs_bp, url_prefix="/api/v1/service-jobs")
    app.register_blueprint(technicians_bp)
    app.register_blueprint(service_configuration_bp)
    app.register_blueprint(technician_dashboard_bp)
    app.register_blueprint(service_job_assignment_bp)
    app.register_blueprint(business_settings_bp)
    app.register_blueprint(service_job_visits_bp)
    app.register_blueprint(technician_visits_bp)
    app.register_blueprint(technician_invitations_bp)
    app.register_blueprint(automations_bp, url_prefix="/api/v1/automations")
    app.register_blueprint(automation_inbox_bp, url_prefix="/api/v1/automations")
    app.register_blueprint(job_checklists_bp, url_prefix="/api/v1/job-checklists")
    app.register_blueprint(job_costing_bp, url_prefix="/api/v1/service-jobs")
    app.register_blueprint(technician_expenses_bp, url_prefix="/api/v1/expense-submissions")
    app.register_blueprint(
        inventory_bp,
        url_prefix="/api/v1/inventory"
    )

    app.register_blueprint(
        inventory_stock_requests_bp,
        url_prefix="/api/v1/inventory"
    )

    # M8 Phase 4 - Inventory Analytics
    app.register_blueprint(
        inventory_dashboard_bp,
        url_prefix="/api/v1/inventory"
    )
    app.register_blueprint(
        customer_communications_bp,
        url_prefix="/api/v1/customer-communications",
    )
    app.register_blueprint(
        service_reminders_bp,
        url_prefix="/api/v1/service-reminders",
    )
    app.register_blueprint(
        business_assistant_bp,
        url_prefix="/api/v1/business-assistant",
    )
    app.register_blueprint(
        notification_center_bp,
        url_prefix="/api/v1/notifications"
    )
    app.register_blueprint(
        notification_preferences_bp,
        url_prefix="/api/v1/notification-preferences",
    )
    app.register_blueprint(
        business_analytics_bp,
        url_prefix="/api/v1/business-analytics",
    )
    app.register_blueprint(technician_performance_bp)
    app.register_blueprint(
        customer_analytics_bp,
        url_prefix="/api/v1/customers"
    )

    app.register_blueprint(job_profitability_bp, url_prefix="/api/v1/job-profitability")
    @app.cli.command("automation-process")
    def automation_process_command():
        """Process a batch of pending automation outbox events."""
        from app.services.automation.worker import process_outbox_batch
        processed = process_outbox_batch(limit=25)
        print(f"Processed {processed} automation event(s).")

    @app.cli.command("customer-communications-process")
    def customer_communications_process_command():
        """Process one batch of queued customer emails."""
        from app.services.customer_communication_worker import (
            process_customer_communication_batch,
        )
        result = process_customer_communication_batch(limit=20)
        print(f"Customer communication result: {result}")

    @app.cli.command("workers-run")
    def workers_run_command():
        """Continuously process automation events, reminders, emails and push alerts."""
        from app.services.automation.worker import process_outbox_batch
        from app.services.customer_communication_worker import (
            process_customer_communication_batch,
        )
        from app.services.service_reminder_worker import queue_due_service_reminders
        from app.services.notification_push_service import process_push_notifications

        poll_interval = 5
        print("BizPilot AI background workers started.")
        print(f"Polling interval: {poll_interval} seconds.")
        print("Press CTRL+C to stop.")

        try:
            while True:
                try:
                    event_count = process_outbox_batch(limit=25)
                    reminder_count = queue_due_service_reminders(limit=50)
                    email_result = process_customer_communication_batch(limit=20)
                    push_count = process_push_notifications(limit=50)

                    if event_count or reminder_count or email_result["claimed"] or push_count:
                        print(
                            f"[WORKER] Events: {event_count} | "
                            f"Due reminders queued: {reminder_count} | "
                            f"Emails: {email_result} | "
                            f"Push notifications: {push_count}"
                        )
                except Exception:
                    db.session.rollback()
                    app.logger.exception("Background worker cycle failed")
                finally:
                    db.session.remove()
                time.sleep(poll_interval)
        except KeyboardInterrupt:
            print("\nBizPilot AI background workers stopped.")

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        token = db.session.get(TokenBlocklist, jwt_payload["jti"])
        return token is not None

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"success": False, "message": "Authentication required"}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"success": False, "message": "Invalid authentication token"}), 401

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        return jsonify({"success": False, "message": "Authentication token expired"}), 401

    return app
