"""Initial migration

Revision ID: 7a828cb0df3d
Revises: 
Create Date: 2026-07-26 18:15:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '7a828cb0df3d'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 1. Create officers table first (referenced by users and fir_records)
    op.create_table(
        'officers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('badge_no', sa.String(), nullable=False),
        sa.Column('rank', sa.String(), nullable=False),
        sa.Column('district', sa.String(), nullable=False),
        sa.Column('station', sa.String(), nullable=False),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('cases_solved', sa.Integer(), nullable=True),
        sa.Column('cases_active', sa.Integer(), nullable=True),
        sa.Column('join_date', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_officers_badge_no'), 'officers', ['badge_no'], unique=True)
    op.create_index(op.f('ix_officers_id'), 'officers', ['id'], unique=False)

    # 2. Create users table (references officers)
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('username', sa.String(), nullable=False),
        sa.Column('hashed_password', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('phone', sa.String(), nullable=False),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('district', sa.String(), nullable=True),
        sa.Column('station', sa.String(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('officer_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['officer_id'], ['officers.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_username'), 'users', ['username'], unique=True)
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_index(op.f('ix_users_phone'), 'users', ['phone'], unique=True)
    op.create_index(op.f('ix_users_id'), 'users', ['id'], unique=False)

    # 3. Create otp_requests table
    op.create_table(
        'otp_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('pending_session_token', sa.String(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('hashed_otp', sa.String(), nullable=False),
        sa.Column('channel', sa.String(), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=True),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('is_verified', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_otp_requests_pending_session_token'), 'otp_requests', ['pending_session_token'], unique=True)
    op.create_index(op.f('ix_otp_requests_id'), 'otp_requests', ['id'], unique=False)

    # 4. Create audit_logs table
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=True),
        sa.Column('username', sa.String(), nullable=False),
        sa.Column('action', sa.String(), nullable=False),
        sa.Column('channel', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('ip_address', sa.String(), nullable=True),
        sa.Column('user_agent', sa.String(), nullable=True),
        sa.Column('details', sa.String(), nullable=True),
        sa.Column('action_type', sa.String(), nullable=True),
        sa.Column('resource_accessed', sa.String(), nullable=True),
        sa.Column('resource_id', sa.String(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_audit_logs_timestamp'), 'audit_logs', ['timestamp'], unique=False)
    op.create_index(op.f('ix_audit_logs_username'), 'audit_logs', ['username'], unique=False)
    op.create_index(op.f('ix_audit_logs_id'), 'audit_logs', ['id'], unique=False)

    # 5. Create suspects table
    op.create_table(
        'suspects',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('aliases', sa.String(), nullable=True),
        sa.Column('known_addresses', sa.Text(), nullable=True),
        sa.Column('linked_fir_ids', sa.TEXT() if op.get_context().dialect.name != 'postgresql' else sa.ARRAY(sa.Integer()), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_suspects_id'), 'suspects', ['id'], unique=False)

    # 6. Create mo_patterns table
    op.create_table(
        'mo_patterns',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('suspect_id', sa.Integer(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('weapon_used', sa.String(), nullable=False),
        sa.Column('time_of_day_pattern', sa.String(), nullable=False),
        sa.Column('location_pattern', sa.String(), nullable=False),
        sa.ForeignKeyConstraint(['suspect_id'], ['suspects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_mo_patterns_id'), 'mo_patterns', ['id'], unique=False)

    # 7. Create victims table (without foreign keys first, added later)
    op.create_table(
        'victims',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('contact_masked', sa.String(), nullable=False),
        sa.Column('fir_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_victims_id'), 'victims', ['id'], unique=False)

    # 8. Create fir_records table
    op.create_table(
        'fir_records',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('fir_no', sa.String(), nullable=False),
        sa.Column('district', sa.String(), nullable=False),
        sa.Column('station', sa.String(), nullable=False),
        sa.Column('crime_type', sa.String(), nullable=False),
        sa.Column('ipc_sections', sa.String(), nullable=False),
        sa.Column('date_reported', sa.DateTime(), nullable=False),
        sa.Column('date_of_offence', sa.DateTime(), nullable=False),
        sa.Column('latitude', sa.Float(), nullable=False),
        sa.Column('longitude', sa.Float(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('brief_facts', sa.Text(), nullable=False),
        sa.Column('punishment_awarded', sa.Text(), nullable=True),
        sa.Column('accused_current_status', sa.String(), nullable=False),
        sa.Column('investigating_officer_id', sa.Integer(), nullable=True),
        sa.Column('victim_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['investigating_officer_id'], ['officers.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['victim_id'], ['victims.id'], ondelete='SET NULL', use_alter=True, name='fk_fir_victim'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_fir_records_fir_no'), 'fir_records', ['fir_no'], unique=True)
    op.create_index(op.f('ix_fir_records_id'), 'fir_records', ['id'], unique=False)

    # 9. Link victims table to fir_records now that both exist
    op.create_foreign_key(
        'fk_victim_fir',
        'victims', 'fir_records',
        ['fir_id'], ['id'],
        ondelete='CASCADE'
    )

def downgrade() -> None:
    op.drop_constraint('fk_victim_fir', 'victims', type_='foreignkey')
    op.drop_index(op.f('ix_fir_records_id'), table_name='fir_records')
    op.drop_index(op.f('ix_fir_records_fir_no'), table_name='fir_records')
    op.drop_table('fir_records')
    op.drop_index(op.f('ix_victims_id'), table_name='victims')
    op.drop_table('victims')
    op.drop_index(op.f('ix_mo_patterns_id'), table_name='mo_patterns')
    op.drop_table('mo_patterns')
    op.drop_index(op.f('ix_suspects_id'), table_name='suspects')
    op.drop_table('suspects')
    op.drop_index(op.f('ix_audit_logs_id'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_username'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_timestamp'), table_name='audit_logs')
    op.drop_table('audit_logs')
    op.drop_index(op.f('ix_otp_requests_id'), table_name='otp_requests')
    op.drop_index(op.f('ix_otp_requests_pending_session_token'), table_name='otp_requests')
    op.drop_table('otp_requests')
    op.drop_index(op.f('ix_users_id'), table_name='users')
    op.drop_index(op.f('ix_users_phone'), table_name='users')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_index(op.f('ix_users_username'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_officers_id'), table_name='officers')
    op.drop_index(op.f('ix_officers_badge_no'), table_name='officers')
    op.drop_table('officers')
