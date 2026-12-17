# Initial migration for the school app.
#
# The project shipped without any migration files, so Django could not
# create the school tables on publish ("Dependency on app with no
# migrations: school", then 'relation "school_user" does not exist').
# The operations are built from the current models so this initial
# migration always matches school/models exactly.
from django.db import migrations
from django.utils.module_loading import import_string


def _reconstruct(obj):
    deconstructed = obj.deconstruct()
    if len(deconstructed) == 4:
        _, path, args, kwargs = deconstructed
    else:
        path, args, kwargs = deconstructed
    return import_string(path)(*args, **kwargs)


def _operations():
    from django.apps import apps

    school_models = list(apps.get_app_config("school").get_models())

    # Order models so foreign keys point at tables that already exist.
    ordered = []
    pending = school_models[:]
    while pending:
        progressed = False
        for model in list(pending):
            deps = {
                field.related_model
                for field in model._meta.local_fields
                if field.related_model in school_models
                and field.related_model is not model
            }
            if deps.issubset(set(ordered)):
                ordered.append(model)
                pending.remove(model)
                progressed = True
        if not progressed:
            # Circular foreign keys (e.g. User <-> Parent): create one
            # model first and add the cyclic fields afterwards.
            ordered.append(pending.pop(0))

    operations = []
    deferred_fields = []
    deferred_constraints = []
    deferred_indexes = []
    created = set()
    for model in ordered:
        fields = []
        included = set()
        for field in list(model._meta.local_fields) + list(
            model._meta.local_many_to_many
        ):
            if (
                field.related_model in school_models
                and field.related_model not in created
                and field.related_model is not model
            ):
                deferred_fields.append((model, field))
                continue
            fields.append((field.name, _reconstruct(field)))
            included.add(field.name)

        options = {}
        if model._meta.db_table != "school_" + model._meta.model_name:
            options["db_table"] = model._meta.db_table
        if model._meta.ordering:
            options["ordering"] = list(model._meta.ordering)
        unique_together = {
            tuple(fields_) for fields_ in model._meta.unique_together
        }
        ready_unique = {
            fields_ for fields_ in unique_together if set(fields_) <= included
        }
        if ready_unique:
            options["unique_together"] = ready_unique
        constraints = []
        for constraint in model._meta.constraints:
            if set(getattr(constraint, "fields", []) or []) <= included:
                constraints.append(_reconstruct(constraint))
            else:
                deferred_constraints.append((model, constraint))
        if constraints:
            options["constraints"] = constraints
        indexes = []
        for index in model._meta.indexes:
            if set(index.fields) <= included:
                indexes.append(_reconstruct(index))
            else:
                deferred_indexes.append((model, index))
        if indexes:
            options["indexes"] = indexes

        operations.append(
            migrations.CreateModel(
                name=model.__name__, fields=fields, options=options
            )
        )
        created.add(model)

    for model, field in deferred_fields:
        operations.append(
            migrations.AddField(
                model_name=model._meta.model_name,
                name=field.name,
                field=_reconstruct(field),
            )
        )
    for model, constraint in deferred_constraints:
        operations.append(
            migrations.AddConstraint(
                model_name=model._meta.model_name,
                constraint=_reconstruct(constraint),
            )
        )
    for model, index in deferred_indexes:
        operations.append(
            migrations.AddIndex(
                model_name=model._meta.model_name,
                index=_reconstruct(index),
            )
        )
    return operations


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = _operations()