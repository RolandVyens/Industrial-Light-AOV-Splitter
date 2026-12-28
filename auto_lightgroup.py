import bpy
from mathutils import Matrix


LOBES = {
    "diffuse": "visible_diffuse",
    "specular": "visible_glossy",
    "transmission": "visible_transmission",
    "volume": "visible_volume_scatter",
}


def _principled_has_emission(node):
    """
    Return True when a Principled BSDF node has emission enabled.

    Blender socket ordering can shift between versions, so prefer named inputs
    and only fall back to the legacy index when needed.
    """
    emission_strength = node.inputs.get("Emission Strength")
    if emission_strength is not None:
        return emission_strength.default_value > 0

    emission_color = node.inputs.get("Emission Color")
    if emission_color is not None:
        rgba = emission_color.default_value
        return any(channel > 0 for channel in rgba[:3])

    try:
        return node.inputs[26].default_value > 0
    except (IndexError, AttributeError, TypeError):
        return False


def setup_driver(source_obj, target_obj, data_path):
    """
    Sets up a driver on target_obj.data_path to copy source_obj.data_path.
    Handles both single values and array properties (like color).
    """
    try:
        # driver_add returns a single FCurve or a list of FCurves (for arrays)
        fcurves = target_obj.driver_add(data_path)
    except TypeError:
        # Property not animatable
        print(f"Property {data_path} is not animatable.")
        return
    except Exception as e:
        print(f"Error adding driver for {data_path}: {e}")
        return

    # Check if it's an array (list returned) or scalar (single FCurve)
    is_array = isinstance(fcurves, list)

    # Normalize to list for iteration
    if not is_array:
        fcurves = [fcurves]

    for fcurve in fcurves:
        driver = fcurve.driver
        driver.type = 'AVERAGE'

        # Remove existing variables to start fresh
        for var in driver.variables:
            driver.variables.remove(var)

        # Create new variable
        var = driver.variables.new()
        var.name = "var"
        var.type = 'SINGLE_PROP'

        # Target the source object
        target = var.targets[0]
        target.id_type = 'OBJECT'
        target.id = source_obj

        # Construct data path
        # Only append index if it was originally returned as a list (meaning it's an array property)
        if is_array and fcurve.array_index >= 0:
             target.data_path = f"data.{data_path}[{fcurve.array_index}]"
        else:
             target.data_path = f"data.{data_path}"

# Comprehensive list of properties to drive for each light type
LIGHT_PROPERTIES = {
    'POINT': [
        'color', 'energy', 'specular_factor', 'diffuse_factor', 'transmission_factor', 'volume_factor',
        'use_shadow', 'shadow_soft_size', 'shadow_buffer_clip_start',
        'use_custom_distance', 'cutoff_distance', 'use_soft_falloff',
        'temperature', 'use_temperature', 'cycles.is_caustics_light', 'exposure'
    ],
    'SPOT': [
        'color', 'energy', 'specular_factor', 'diffuse_factor', 'transmission_factor', 'volume_factor',
        'use_shadow', 'shadow_soft_size', 'shadow_buffer_clip_start',
        'use_custom_distance', 'cutoff_distance', 'use_soft_falloff',
        'spot_size', 'spot_blend', 'show_cone', 'use_square',
        'temperature', 'use_temperature', 'cycles.is_caustics_light', 'exposure'
    ],
    'AREA': [
        'color', 'energy', 'specular_factor', 'diffuse_factor', 'transmission_factor', 'volume_factor',
        'use_shadow', 'shadow_soft_size', 'shadow_buffer_clip_start',
        'use_custom_distance', 'cutoff_distance',
        'shape', 'size', 'size_y', 'spread',
        'temperature', 'use_temperature', 'cycles.is_caustics_light', 'cycles.is_portal', 'exposure'
    ],
    'SUN': [
        'color', 'energy', 'specular_factor', 'diffuse_factor', 'transmission_factor', 'volume_factor',
        'use_shadow', 'shadow_soft_size', 'shadow_buffer_clip_start',
        'angle',
        'shadow_cascade_max_distance', 'shadow_cascade_count', 'shadow_cascade_exponent', 'shadow_cascade_fade',
        'temperature', 'use_temperature', 'cycles.is_caustics_light', 'exposure'
    ]
}


def _layer_lights(layer):
    """Visit direct members only, so an excluded subtree stays excluded."""
    lights = {}

    def visit(node, inside=False):
        if node.exclude:
            return
        collection = node.collection
        inside = inside or collection.name.startswith("lgt_")
        if inside:
            for obj in collection.objects:
                if obj.type == 'LIGHT' and not (obj.parent and obj.parent.type == 'LIGHT'):
                    lights.setdefault(obj, set()).add(collection)
        for child in node.children:
            visit(child, inside)

    visit(layer.layer_collection)
    return lights


def _split_children(scene):
    """Index once per operation. Support splits made before the lobe tag existed."""
    result = {}
    for child in scene.objects:
        master = child.parent
        if child.type != 'LIGHT' or not master or master.type != 'LIGHT':
            continue
        lobe = child.get("_las_lobe")
        if not lobe:
            lobe = child.name.rpartition("_")[2]
            if child.name != f"{master.name}_{lobe}" or not child.lightgroup.startswith(f"{lobe}_"):
                continue
        if lobe in LOBES:
            result.setdefault(master, {})[lobe] = child
    return result


def _ensure_group(layer, name):
    # Never claim an existing user group or prune unrelated groups.
    if name not in layer.lightgroups:
        group = layer.lightgroups.add(name=name)
        if group.name not in layer.las_created_lightgroups:
            layer.las_created_lightgroups.add().name = group.name


def _create_split_lights(master_obj, collections, existing, large_scale):
    """Object data and drivers are shared by all View Layers."""
    lobes = [key for key, attr in LOBES.items() if getattr(master_obj, attr)]
    if not lobes:
        return []

    original_hidden = master_obj.get("_las_original_hide_render", False if existing else master_obj.hide_render)
    children = []
    for index, lobe in enumerate(lobes):
        suffix = f"_{lobe}"
        child_obj = existing.get(lobe)
        if child_obj is None:
            # Create new light by copying master (preserves Light Linking, etc.)
            child_obj = master_obj.copy()
            child_obj.data = master_obj.data.copy()
            child_obj.name = f"{master_obj.name}{suffix}"
            child_obj.data.name = f"{master_obj.data.name}{suffix}"

            # Clear animation data (drivers) from copy
            if child_obj.animation_data:
                child_obj.animation_data_clear()
            if child_obj.data.animation_data:
                child_obj.data.animation_data_clear()

        elif child_obj.data == master_obj.data:
            child_obj.data = master_obj.data.copy()

        legacy = lobe in existing and "_las_lobe" not in child_obj
        child_obj["_las_lobe"] = lobe
        # A light can belong to different enabled collections in different layers.
        for collection in collections:
            if child_obj.name not in collection.objects:
                collection.objects.link(child_obj)
        # 1.0 linked nested lights to the lgt_ ancestor, bypassing child exclusions.
        if legacy:
            for old in child_obj.users_collection:
                if old.is_editable and old.name.startswith("lgt_") and master_obj.name not in old.objects:
                    old.objects.unlink(child_obj)

        if child_obj.parent != master_obj:
            child_obj.parent = master_obj
            child_obj.matrix_parent_inverse = Matrix.Identity(4)
        child_obj.location = (0, 0, 0.002 * index if large_scale else 0)
        child_obj.rotation_euler = (0, 0, 0)
        child_obj.scale = (1, 1, 1)
        for key, attr in LOBES.items():
            setattr(child_obj, attr, key == lobe)
        child_obj.hide_render = original_hidden
        child_obj.constraints.clear()
        child_obj.lightgroup = f"{lobe}_{_base_name(master_obj)}"
        children.append(child_obj)

        # Setup Drivers
        # Use the comprehensive LIGHT_PROPERTIES dict
        light_type = master_obj.data.type
        data_paths = LIGHT_PROPERTIES.get(light_type, [])

        # Add legacy fallback for older Blender versions if needed, or just rely on hasattr check
        if not data_paths:
             # Fallback for unknown types or if dict is missing something
             data_paths = ["color", "energy"]

        for path in data_paths:
            # Check if property exists (handling nested paths like cycles.is_portal)
            prop_exists = True
            if "." in path:
                parts = path.split(".")
                curr = child_obj.data
                try:
                    for part in parts:
                        curr = getattr(curr, part)
                except AttributeError:
                    prop_exists = False
            else:
                if not hasattr(child_obj.data, path):
                    prop_exists = False

            if not prop_exists:
                continue

            try:
                setup_driver(master_obj, child_obj.data, path)
            except Exception as e:
                print(f"Failed to setup driver for {path}: {e}")

    master_obj["_las_original_hide_render"] = original_hidden
    master_obj.hide_render = True
    return children


def _base_name(master):
    return master.name.split(".", 1)[0] or master.name


def _configure_children(layer, children):
    for child in children:
        _ensure_group(layer, child.lightgroup)
        child.hide_set(True, view_layer=layer)


def create_split_lights(master_obj, collection):
    """Single-light API for scripts that operate on the current View Layer."""
    scene = bpy.context.scene
    existing = _split_children(scene).get(master_obj, {})
    children = _create_split_lights(master_obj, [collection], existing, scene.LAS_fixMissingLight)
    _configure_children(bpy.context.view_layer, children)


def auto_lightgroup():
    make_light_aovs(bpy.context.scene, [bpy.context.view_layer], advanced=False)


def auto_lightaov():
    make_light_aovs(bpy.context.scene, [bpy.context.view_layer], advanced=True)


def make_light_aovs(scene, layers, *, advanced):
    # Snapshot all paths before linking objects, which invalidates layer collections.
    plans = [(layer, _layer_lights(layer)) for layer in layers]
    sources = {}
    for _, lights in plans:
        for master, collections in lights.items():
            sources.setdefault(master, set()).update(collections)

    splits = {}
    skipped = set()
    if advanced:
        existing = _split_children(scene)
        for layer in layers:
            _restore_test(layer)
    for master, collections in sources.items():
        if not master.is_editable or (advanced and not all(c.is_editable for c in collections)):
            skipped.add(master)
            continue
        master.lightgroup = _base_name(master)
        if advanced:
            splits[master] = _create_split_lights(
                master, collections, existing.get(master, {}), scene.LAS_fixMissingLight
            )

    for layer, lights in plans:
        for master in lights:
            if master in skipped:
                continue
            _ensure_group(layer, master.lightgroup)
            _configure_children(layer, splits.get(master, ()))
    return len(sources) - len(skipped), len(skipped)


def _is_emissive(obj):
    for slot in obj.material_slots:
        material = slot.material
        if material and material.node_tree:
            for node in material.node_tree.nodes:
                if node.type == "EMISSION" or (node.type == "BSDF_PRINCIPLED" and _principled_has_emission(node)):
                    return True
    return False


def auto_assign_world(scene=None, layers=None):
    world = (scene or bpy.context.scene).world
    if layers is None:
        layers = [bpy.context.view_layer]
    changed_world = 0
    if world and not world.lightgroup and world.is_editable:
        world.lightgroup = "env"
        changed_world = 1

    if world and world.lightgroup:
        for layer in layers:
            _ensure_group(layer, world.lightgroup)
    return changed_world


def assign_missing_object(layers=None):
    if layers is None:
        layers = [bpy.context.view_layer]
    changed_objects = 0
    checked = set()
    for layer in layers:
        # Direct script calls can follow a collection link before the layer syncs.
        layer.update()
        has_emission = False
        for obj in layer.objects:
            if obj not in checked and not obj.lightgroup and obj.is_editable and obj.material_slots:
                checked.add(obj)
                if _is_emissive(obj):
                    obj.lightgroup = "emissive_default"
                    changed_objects += 1
            if obj.lightgroup == "emissive_default":
                has_emission = True
        if has_emission:
            _ensure_group(layer, "emissive_default")
    return changed_objects


def clean_split_lights(master_obj, split=None):
    if split is None:
        split = _split_children(bpy.context.scene).get(master_obj, {})
    if split or "_las_original_hide_render" in master_obj:
        master_obj.hide_render = master_obj.get("_las_original_hide_render", False)
        if "_las_original_hide_render" in master_obj:
            del master_obj["_las_original_hide_render"]
        for child in split.values():
            bpy.data.objects.remove(child, do_unlink=True)


def auto_clean_lightaov(scene=None, layers=None):
    scene = scene or bpy.context.scene
    if layers is None:
        layers = [bpy.context.view_layer]
    masters = set()
    for layer in layers:
        _restore_test(layer)
        masters.update(_layer_lights(layer))

    # Removing an object affects every layer. Keep splits still used elsewhere.
    remaining = [layer for layer in scene.view_layers if layer not in layers]
    children = _split_children(scene)
    if not remaining:
        # Also restore previously processed lights excluded since the last run.
        masters.update(obj for obj in scene.objects if "_las_original_hide_render" in obj and "_las_lobe" not in obj)
    for master in masters:
        if not master.is_editable:
            continue
        split = children.get(master, {})
        other_layers = [v for v in remaining if master.name in v.objects]
        if any(child.lightgroup in v.lightgroups for child in split.values() for v in other_layers):
            continue
        clean_split_lights(master, split)
        if (any(master.lightgroup in v.las_created_lightgroups for v in layers)
                and not any(master.lightgroup in v.lightgroups for v in other_layers)):
            master.lightgroup = ""

    for layer in layers:
        for item in layer.las_created_lightgroups:
            group = layer.lightgroups.get(item.name)
            if group:
                layer.lightgroups.remove(group)
        layer.las_created_lightgroups.clear()


def _restore_test(layer):
    if not layer.LAS_test_active:
        return
    for item in layer.las_test_backup:
        obj = layer.objects.get(item.name)
        if obj:
            obj.hide_set(item.hide_eye, view_layer=layer)
    layer.las_test_backup.clear()
    layer.LAS_test_active = False


def toggle_test_mode(scene=None, layers=None):
    scene = scene or bpy.context.scene
    if layers is None:
        layers = [bpy.context.view_layer]
    # A mixed selection always restores first, never invert the layers separately.
    if any(layer.LAS_test_active for layer in layers):
        for layer in layers:
            _restore_test(layer)
        return True

    children = _split_children(scene)
    for layer in layers:
        layer.las_test_backup.clear()
        for master in _layer_lights(layer):
            visible = [obj for obj in children.get(master, {}).values() if obj.name in layer.objects]
            if not visible:
                continue
            for obj in [master, *visible]:
                item = layer.las_test_backup.add()
                item.name = obj.name
                item.hide_eye = obj.hide_get(view_layer=layer)
                obj.hide_set(obj == master, view_layer=layer)
        layer.LAS_test_active = bool(layer.las_test_backup)
    return any(layer.LAS_test_active for layer in layers)
