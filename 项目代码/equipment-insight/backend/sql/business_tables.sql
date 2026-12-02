-- 设备智察：菜单对应的业务表（PostgreSQL 16）
-- 报警规则、报警记录、研判报告沿用已有的 alert_rules、alert_events、analysis_reports、analysis_runs。
-- 测点采样沿用 telemetry_receipts。本文件只补台账和后续业务单据。
-- 这些表只存人确认之后的事实。没有触发器做自动派工、自动扣库存或自动放行。

CREATE TABLE production_lines (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    plant_id varchar(80) NOT NULL,
    line_code varchar(40) NOT NULL,
    name varchar(80) NOT NULL,
    line_kind varchar(20) NOT NULL,
    supervisor_name varchar(80) NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_production_line UNIQUE (plant_id, line_code),
    CONSTRAINT ck_line_kind CHECK (line_kind IN ('production', 'utility'))
);

COMMENT ON TABLE production_lines IS '产线。机加、装配是 production，动力站是 utility。';

CREATE TABLE equipment (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    plant_id varchar(80) NOT NULL,
    device_id varchar(100) NOT NULL,
    name varchar(100) NOT NULL,
    equipment_type varchar(80) NOT NULL,
    line_id uuid NOT NULL REFERENCES production_lines (id),
    owner_name varchar(80) NOT NULL DEFAULT '',
    model_key varchar(80) NOT NULL DEFAULT '',
    status varchar(20) NOT NULL DEFAULT 'in_service',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_equipment_device UNIQUE (device_id),
    CONSTRAINT ck_equipment_status CHECK (status IN ('in_service', 'stopped', 'scrapped'))
);

COMMENT ON TABLE equipment IS '设备台账。device_id 与测点、告警里的设备编号相同。';
COMMENT ON COLUMN equipment.owner_name IS '责任技师。班长看产线，不写在这列。';

CREATE TABLE equipment_channels (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    channel varchar(80) NOT NULL,
    unit varchar(40) NOT NULL DEFAULT '',
    description text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_equipment_channel UNIQUE (device_id, channel)
);

COMMENT ON TABLE equipment_channels IS '设备数据里的通道档案。采样行仍在 telemetry_receipts。';

CREATE TABLE runtime_daily (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    stat_date date NOT NULL,
    running_seconds integer NOT NULL DEFAULT 0,
    stopped_seconds integer NOT NULL DEFAULT 0,
    alert_seconds integer NOT NULL DEFAULT 0,
    sample_count integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_runtime_day UNIQUE (device_id, stat_date),
    CONSTRAINT ck_runtime_non_negative CHECK (
        running_seconds >= 0
        AND stopped_seconds >= 0
        AND alert_seconds >= 0
        AND sample_count >= 0
    )
);

COMMENT ON TABLE runtime_daily IS '按天汇总的开机、停机、报警时长。没有汇总任务时这张表是空的。';

CREATE TABLE repair_orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    order_no varchar(40) NOT NULL,
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    alert_event_id uuid NULL REFERENCES alert_events (id),
    status varchar(20) NOT NULL DEFAULT 'pending',
    assignee varchar(80) NULL,
    summary text NOT NULL DEFAULT '',
    opened_by varchar(80) NOT NULL,
    opened_at timestamptz NOT NULL,
    finished_at timestamptz NULL,
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_repair_order_no UNIQUE (order_no),
    CONSTRAINT ck_repair_status CHECK (
        status IN ('pending', 'in_progress', 'waiting_parts', 'done', 'cancelled')
    )
);

CREATE INDEX ix_repair_orders_device ON repair_orders (device_id);
CREATE INDEX ix_repair_orders_alert ON repair_orders (alert_event_id);

COMMENT ON TABLE repair_orders IS '故障维修单。assignee 为空表示还没有人派工。完工不关闭告警。';

CREATE TABLE inspection_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    shift_date date NOT NULL,
    shift_code varchar(40) NOT NULL,
    actor varchar(80) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'open',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_inspection_shift UNIQUE (device_id, shift_date, shift_code),
    CONSTRAINT ck_inspection_status CHECK (status IN ('open', 'done', 'missed'))
);

CREATE TABLE inspection_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    record_id uuid NOT NULL REFERENCES inspection_records (id),
    item_name varchar(120) NOT NULL,
    result varchar(20) NOT NULL DEFAULT 'pending',
    note text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_inspection_item_result CHECK (result IN ('pending', 'pass', 'fail'))
);

CREATE INDEX ix_inspection_items_record ON inspection_items (record_id);

COMMENT ON TABLE inspection_records IS '一班一台设备的点检单。漏检记 missed，不当成维修完工。';

CREATE TABLE maintenance_plans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    name varchar(100) NOT NULL,
    interval_hours integer NOT NULL,
    last_runtime_hours integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_maintenance_interval CHECK (interval_hours > 0),
    CONSTRAINT ck_maintenance_last_hours CHECK (last_runtime_hours >= 0)
);

CREATE INDEX ix_maintenance_plans_device ON maintenance_plans (device_id);

CREATE TABLE maintenance_orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id uuid NOT NULL REFERENCES maintenance_plans (id),
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    status varchar(20) NOT NULL DEFAULT 'pending',
    due_runtime_hours integer NOT NULL,
    assignee varchar(80) NULL,
    finished_at timestamptz NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_maintenance_order_status CHECK (
        status IN ('pending', 'in_progress', 'done', 'cancelled')
    ),
    CONSTRAINT ck_maintenance_due_hours CHECK (due_runtime_hours >= 0)
);

CREATE INDEX ix_maintenance_orders_plan ON maintenance_orders (plan_id);

COMMENT ON TABLE maintenance_orders IS '保养单，和故障维修单分开。做完不关闭告警。';

CREATE TABLE spare_parts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    part_code varchar(80) NOT NULL,
    name varchar(120) NOT NULL,
    equipment_type varchar(80) NOT NULL DEFAULT '',
    unit varchar(20) NOT NULL DEFAULT '件',
    stock_qty integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_spare_part_code UNIQUE (part_code),
    CONSTRAINT ck_spare_stock CHECK (stock_qty >= 0)
);

CREATE TABLE spare_issues (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    spare_part_id uuid NOT NULL REFERENCES spare_parts (id),
    repair_order_id uuid NULL REFERENCES repair_orders (id),
    qty integer NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'requested',
    requested_by varchar(80) NOT NULL,
    issued_by varchar(80) NULL,
    issued_at timestamptz NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_spare_issue_qty CHECK (qty > 0),
    CONSTRAINT ck_spare_issue_status CHECK (status IN ('requested', 'issued', 'cancelled'))
);

CREATE INDEX ix_spare_issues_part ON spare_issues (spare_part_id);
CREATE INDEX ix_spare_issues_repair ON spare_issues (repair_order_id);

COMMENT ON TABLE spare_issues IS '领用申请。requested 不扣库存，issued 才表示库管已经出库。';

CREATE TABLE production_orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    order_no varchar(40) NOT NULL,
    line_id uuid NOT NULL REFERENCES production_lines (id),
    product_name varchar(120) NOT NULL,
    planned_qty integer NOT NULL,
    remaining_qty integer NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'running',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_production_order_no UNIQUE (order_no),
    CONSTRAINT ck_production_qty CHECK (planned_qty >= 0 AND remaining_qty >= 0),
    CONSTRAINT ck_production_order_status CHECK (status IN ('running', 'held', 'finished'))
);

CREATE INDEX ix_production_orders_line ON production_orders (line_id);

COMMENT ON TABLE production_orders IS '产线在制工单，不是维修单。动力站没有自己的产品单。';

CREATE TABLE downtime_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id varchar(100) NOT NULL REFERENCES equipment (device_id),
    alert_event_id uuid NULL REFERENCES alert_events (id),
    production_order_id uuid NULL REFERENCES production_orders (id),
    started_at timestamptz NOT NULL,
    ended_at timestamptz NULL,
    reason text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_downtime_device ON downtime_records (device_id);
CREATE INDEX ix_downtime_alert ON downtime_records (alert_event_id);

CREATE TABLE downtime_line_impacts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    downtime_id uuid NOT NULL REFERENCES downtime_records (id),
    line_id uuid NOT NULL REFERENCES production_lines (id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_downtime_line UNIQUE (downtime_id, line_id)
);

COMMENT ON TABLE downtime_line_impacts IS '一条停机影响哪些产线。动力设备可以同时挂机加和装配。';

CREATE TABLE quality_holds (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    production_order_id uuid NOT NULL REFERENCES production_orders (id),
    alert_event_id uuid NULL REFERENCES alert_events (id),
    status varchar(20) NOT NULL DEFAULT 'pending',
    inspector varchar(80) NULL,
    decided_at timestamptz NULL,
    note text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_quality_hold_status CHECK (status IN ('pending', 'passed', 'rejected'))
);

CREATE INDEX ix_quality_holds_order ON quality_holds (production_order_id);
CREATE INDEX ix_quality_holds_alert ON quality_holds (alert_event_id);

COMMENT ON TABLE quality_holds IS '待检批次。默认 pending。质检点合格才改成 passed，报告不能改这一列。';

CREATE TABLE shift_handovers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    line_id uuid NOT NULL REFERENCES production_lines (id),
    shift_date date NOT NULL,
    shift_code varchar(40) NOT NULL,
    from_actor varchar(80) NOT NULL,
    to_actor varchar(80) NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_handover_shift UNIQUE (line_id, shift_date, shift_code)
);

CREATE TABLE shift_handover_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    handover_id uuid NOT NULL REFERENCES shift_handovers (id),
    item_kind varchar(40) NOT NULL,
    reference_id uuid NOT NULL,
    note text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_handover_item_kind CHECK (
        item_kind IN ('open_alert', 'open_repair', 'spare_pending', 'quality_hold')
    )
);

CREATE INDEX ix_handover_items_handover ON shift_handover_items (handover_id);

COMMENT ON TABLE shift_handovers IS '交接班。只记下未关闭事项的编号，不删除告警、维修、备件或待检。';
COMMENT ON COLUMN shift_handover_items.reference_id IS '指向告警、维修单、领用或待检的主键，不设级联删除。';

CREATE TABLE knowledge_cases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    alert_event_id uuid NOT NULL REFERENCES alert_events (id),
    passage_id uuid NULL REFERENCES knowledge_passages (id),
    status varchar(20) NOT NULL DEFAULT 'pending_review',
    summary text NOT NULL DEFAULT '',
    reviewer varchar(80) NULL,
    reviewed_at timestamptz NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_knowledge_case_status CHECK (
        status IN ('pending_review', 'accepted', 'rejected')
    )
);

CREATE INDEX ix_knowledge_cases_alert ON knowledge_cases (alert_event_id);

COMMENT ON TABLE knowledge_cases IS '关闭后的反馈先待审核。accepted 才挂到知识条目，不新开告警。';
