# SPDX-License-Identifier: AGPL-3.0-or-later
"""A UUID on every email address, phone and address, so API clients can name one to change or remove it (#181).

Added empty, filled one per row (a callable default would give every existing row the same value), then made unique
and required. Old history rows take the UUID of the row they describe, or a new one when that row is gone.
"""

import uuid

import pgtrigger.compiler
import pgtrigger.migrations
from django.db import migrations, models

FILL = """
UPDATE people_address SET uuid = gen_random_uuid();
UPDATE people_addressevent e SET uuid = COALESCE((SELECT r.uuid FROM people_address r WHERE r.id = e.pgh_obj_id), gen_random_uuid());
UPDATE people_emailaddress SET uuid = gen_random_uuid();
UPDATE people_emailaddressevent e SET uuid = COALESCE((SELECT r.uuid FROM people_emailaddress r WHERE r.id = e.pgh_obj_id), gen_random_uuid());
UPDATE people_phone SET uuid = gen_random_uuid();
UPDATE people_phoneevent e SET uuid = COALESCE((SELECT r.uuid FROM people_phone r WHERE r.id = e.pgh_obj_id), gen_random_uuid());
"""


class Migration(migrations.Migration):
    dependencies = [
        ("people", "0003_duplicates_and_merges"),
    ]

    operations = [
        pgtrigger.migrations.RemoveTrigger(
            model_name="address",
            name="insert_insert",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="address",
            name="update_update",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="address",
            name="delete_delete",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="emailaddress",
            name="insert_insert",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="emailaddress",
            name="update_update",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="emailaddress",
            name="delete_delete",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="phone",
            name="insert_insert",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="phone",
            name="update_update",
        ),
        pgtrigger.migrations.RemoveTrigger(
            model_name="phone",
            name="delete_delete",
        ),
        migrations.AddField(
            model_name="address",
            name="uuid",
            field=models.UUIDField(editable=False, null=True, verbose_name="UUID"),
        ),
        migrations.AddField(
            model_name="addressevent",
            name="uuid",
            field=models.UUIDField(editable=False, null=True, verbose_name="UUID"),
        ),
        migrations.AddField(
            model_name="emailaddress",
            name="uuid",
            field=models.UUIDField(editable=False, null=True, verbose_name="UUID"),
        ),
        migrations.AddField(
            model_name="emailaddressevent",
            name="uuid",
            field=models.UUIDField(editable=False, null=True, verbose_name="UUID"),
        ),
        migrations.AddField(
            model_name="phone",
            name="uuid",
            field=models.UUIDField(editable=False, null=True, verbose_name="UUID"),
        ),
        migrations.AddField(
            model_name="phoneevent",
            name="uuid",
            field=models.UUIDField(editable=False, null=True, verbose_name="UUID"),
        ),
        migrations.RunSQL(FILL, migrations.RunSQL.noop),
        migrations.AlterField(
            model_name="address",
            name="uuid",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True, verbose_name="UUID"),
        ),
        migrations.AlterField(
            model_name="addressevent",
            name="uuid",
            field=models.UUIDField(default=uuid.uuid4, editable=False, verbose_name="UUID"),
        ),
        migrations.AlterField(
            model_name="emailaddress",
            name="uuid",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True, verbose_name="UUID"),
        ),
        migrations.AlterField(
            model_name="emailaddressevent",
            name="uuid",
            field=models.UUIDField(default=uuid.uuid4, editable=False, verbose_name="UUID"),
        ),
        migrations.AlterField(
            model_name="phone",
            name="uuid",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True, verbose_name="UUID"),
        ),
        migrations.AlterField(
            model_name="phoneevent",
            name="uuid",
            field=models.UUIDField(default=uuid.uuid4, editable=False, verbose_name="UUID"),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="address",
            trigger=pgtrigger.compiler.Trigger(
                name="insert_insert",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    func='INSERT INTO "people_addressevent" ("country", "created_at", "id", "is_preferred", "line1", "line2", "line3", "locality", "no_mail", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "postal_code", "region", "type_id", "updated_at", "uuid") VALUES (NEW."country", NEW."created_at", NEW."id", NEW."is_preferred", NEW."line1", NEW."line2", NEW."line3", NEW."locality", NEW."no_mail", NEW."organization_id", NEW."person_id", _pgh_attach_context(), NOW(), \'insert\', NEW."id", NEW."postal_code", NEW."region", NEW."type_id", NEW."updated_at", NEW."uuid"); RETURN NULL;',
                    hash="5998728822fd50de16b645c2fdc159b833ee4843",
                    operation="INSERT",
                    pgid="pgtrigger_insert_insert_e3f03",
                    table="people_address",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="address",
            trigger=pgtrigger.compiler.Trigger(
                name="update_update",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    condition="WHEN (OLD.* IS DISTINCT FROM NEW.*)",
                    func='INSERT INTO "people_addressevent" ("country", "created_at", "id", "is_preferred", "line1", "line2", "line3", "locality", "no_mail", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "postal_code", "region", "type_id", "updated_at", "uuid") VALUES (NEW."country", NEW."created_at", NEW."id", NEW."is_preferred", NEW."line1", NEW."line2", NEW."line3", NEW."locality", NEW."no_mail", NEW."organization_id", NEW."person_id", _pgh_attach_context(), NOW(), \'update\', NEW."id", NEW."postal_code", NEW."region", NEW."type_id", NEW."updated_at", NEW."uuid"); RETURN NULL;',
                    hash="a534f32a371adabc51d29cb4ed7fd1a377cc25f8",
                    operation="UPDATE",
                    pgid="pgtrigger_update_update_9a42e",
                    table="people_address",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="address",
            trigger=pgtrigger.compiler.Trigger(
                name="delete_delete",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    func='INSERT INTO "people_addressevent" ("country", "created_at", "id", "is_preferred", "line1", "line2", "line3", "locality", "no_mail", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "postal_code", "region", "type_id", "updated_at", "uuid") VALUES (OLD."country", OLD."created_at", OLD."id", OLD."is_preferred", OLD."line1", OLD."line2", OLD."line3", OLD."locality", OLD."no_mail", OLD."organization_id", OLD."person_id", _pgh_attach_context(), NOW(), \'delete\', OLD."id", OLD."postal_code", OLD."region", OLD."type_id", OLD."updated_at", OLD."uuid"); RETURN NULL;',
                    hash="013317f1dba53e8c9943b4df39909510a3c10e41",
                    operation="DELETE",
                    pgid="pgtrigger_delete_delete_d8fae",
                    table="people_address",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="emailaddress",
            trigger=pgtrigger.compiler.Trigger(
                name="insert_insert",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    func='INSERT INTO "people_emailaddressevent" ("created_at", "email", "id", "is_preferred", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "type_id", "updated_at", "uuid") VALUES (NEW."created_at", NEW."email", NEW."id", NEW."is_preferred", NEW."organization_id", NEW."person_id", _pgh_attach_context(), NOW(), \'insert\', NEW."id", NEW."type_id", NEW."updated_at", NEW."uuid"); RETURN NULL;',
                    hash="4161ba565625ea9b317f2402b8bd0304259f1c98",
                    operation="INSERT",
                    pgid="pgtrigger_insert_insert_701d3",
                    table="people_emailaddress",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="emailaddress",
            trigger=pgtrigger.compiler.Trigger(
                name="update_update",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    condition="WHEN (OLD.* IS DISTINCT FROM NEW.*)",
                    func='INSERT INTO "people_emailaddressevent" ("created_at", "email", "id", "is_preferred", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "type_id", "updated_at", "uuid") VALUES (NEW."created_at", NEW."email", NEW."id", NEW."is_preferred", NEW."organization_id", NEW."person_id", _pgh_attach_context(), NOW(), \'update\', NEW."id", NEW."type_id", NEW."updated_at", NEW."uuid"); RETURN NULL;',
                    hash="8d14130adb41c262fef0cdb1b62ca9869c2748eb",
                    operation="UPDATE",
                    pgid="pgtrigger_update_update_cfd08",
                    table="people_emailaddress",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="emailaddress",
            trigger=pgtrigger.compiler.Trigger(
                name="delete_delete",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    func='INSERT INTO "people_emailaddressevent" ("created_at", "email", "id", "is_preferred", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "type_id", "updated_at", "uuid") VALUES (OLD."created_at", OLD."email", OLD."id", OLD."is_preferred", OLD."organization_id", OLD."person_id", _pgh_attach_context(), NOW(), \'delete\', OLD."id", OLD."type_id", OLD."updated_at", OLD."uuid"); RETURN NULL;',
                    hash="a2deda31ed53acb5f7afb45de2e32bb846a39242",
                    operation="DELETE",
                    pgid="pgtrigger_delete_delete_eabca",
                    table="people_emailaddress",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="phone",
            trigger=pgtrigger.compiler.Trigger(
                name="insert_insert",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    func='INSERT INTO "people_phoneevent" ("created_at", "extension", "id", "is_preferred", "no_calls", "no_texts", "number", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "type_id", "updated_at", "uuid") VALUES (NEW."created_at", NEW."extension", NEW."id", NEW."is_preferred", NEW."no_calls", NEW."no_texts", NEW."number", NEW."organization_id", NEW."person_id", _pgh_attach_context(), NOW(), \'insert\', NEW."id", NEW."type_id", NEW."updated_at", NEW."uuid"); RETURN NULL;',
                    hash="524d15aa6ce0f27c02de68f642a6fef40d82d8a4",
                    operation="INSERT",
                    pgid="pgtrigger_insert_insert_a1b50",
                    table="people_phone",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="phone",
            trigger=pgtrigger.compiler.Trigger(
                name="update_update",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    condition="WHEN (OLD.* IS DISTINCT FROM NEW.*)",
                    func='INSERT INTO "people_phoneevent" ("created_at", "extension", "id", "is_preferred", "no_calls", "no_texts", "number", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "type_id", "updated_at", "uuid") VALUES (NEW."created_at", NEW."extension", NEW."id", NEW."is_preferred", NEW."no_calls", NEW."no_texts", NEW."number", NEW."organization_id", NEW."person_id", _pgh_attach_context(), NOW(), \'update\', NEW."id", NEW."type_id", NEW."updated_at", NEW."uuid"); RETURN NULL;',
                    hash="d9a3dd6e6f225ddb0fd6fac95d2dc27907118621",
                    operation="UPDATE",
                    pgid="pgtrigger_update_update_ce699",
                    table="people_phone",
                    when="AFTER",
                ),
            ),
        ),
        pgtrigger.migrations.AddTrigger(
            model_name="phone",
            trigger=pgtrigger.compiler.Trigger(
                name="delete_delete",
                sql=pgtrigger.compiler.UpsertTriggerSql(
                    func='INSERT INTO "people_phoneevent" ("created_at", "extension", "id", "is_preferred", "no_calls", "no_texts", "number", "organization_id", "person_id", "pgh_context_id", "pgh_created_at", "pgh_label", "pgh_obj_id", "type_id", "updated_at", "uuid") VALUES (OLD."created_at", OLD."extension", OLD."id", OLD."is_preferred", OLD."no_calls", OLD."no_texts", OLD."number", OLD."organization_id", OLD."person_id", _pgh_attach_context(), NOW(), \'delete\', OLD."id", OLD."type_id", OLD."updated_at", OLD."uuid"); RETURN NULL;',
                    hash="2992ed0dbfb22ab67655890cde36331b11efed61",
                    operation="DELETE",
                    pgid="pgtrigger_delete_delete_55e00",
                    table="people_phone",
                    when="AFTER",
                ),
            ),
        ),
    ]
