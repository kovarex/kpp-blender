# Mantaflow's fluids: smoke, fire and liquids baked at a low resolution, with their solvers' settings, obstacles, noise,
# guides, meshes, spray and force fields; the grids, meshes and particles of the last frames.
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import tempfile

folder = tempfile.mkdtemp()
FRAMES = 8


def fluid_modifier(obj, kind):
    m = obj.modifiers.new('fluid', 'FLUID')
    m.fluid_type = kind
    return {'DOMAIN': lambda: m.domain_settings, 'FLOW': lambda: m.flow_settings,
        'EFFECTOR': lambda: m.effector_settings}[kind]()


def settle(owner, settings):
    for k, v in settings.items():
        setattr(owner, k, v)


def baked(kind, domain_settings={}, flow_settings={}, obstacle=None, extra=None):
    fresh()
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, FRAMES
    cache = tempfile.mkdtemp(dir=folder)
    bpy.ops.mesh.primitive_cube_add(size=4)
    domain_object = bpy.context.object
    domain = fluid_modifier(domain_object, 'DOMAIN')
    domain.domain_type = kind
    domain.cache_directory = cache
    domain.cache_type = 'ALL'
    domain.cache_data_format = 'UNI'
    domain.cache_frame_start, domain.cache_frame_end = 1, FRAMES
    domain.resolution_max = 16
    settle(domain, domain_settings)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.7, segments=12, ring_count=8,
        location=(0.3, -0.2, -1.0 if kind == 'GAS' else 0.8))
    flow_object = bpy.context.object
    flow = fluid_modifier(flow_object, 'FLOW')
    flow.flow_type = 'SMOKE' if kind == 'GAS' else 'LIQUID'
    flow.flow_behavior = 'INFLOW' if kind == 'GAS' else 'GEOMETRY'
    settle(flow, flow_settings)
    if obstacle:
        bpy.ops.mesh.primitive_cube_add(size=0.9, location=(0.2, 0.3, 0.4 if kind == 'GAS' else -0.9),
            rotation=(0.3, 0.2, 0))
        settle(fluid_modifier(bpy.context.object, 'EFFECTOR'), obstacle)
    if extra:
        extra(scene, domain, flow_object)
    with bpy.context.temp_override(object=domain_object, active_object=domain_object):
        bpy.context.view_layer.objects.active = domain_object
        bpy.ops.fluid.bake_all()
    lines = []
    for frame in range(1, FRAMES + 1):
        scene.frame_set(frame)
        evaluated = domain_object.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if frame not in (2, 5, FRAMES):
            continue
        d = next(m for m in evaluated.modifiers if m.type == 'FLUID').domain_settings
        lines.append('frame %d resolution %s cells %s' % (frame, tuple(d.domain_resolution),
            numbers(np.array(d.cell_size))))
        if kind == 'GAS':
            for grid in ('density_grid', 'flame_grid', 'color_grid', 'velocity_grid', 'temperature_grid', 'heat_grid'):
                if hasattr(d, grid):
                    lines.append('frame %d %s %s' % (frame, grid,
                        numbers(np.array(getattr(d, grid), dtype=np.float32))))
        else:
            lines += mesh_lines(evaluated.data, 'frame %d mesh' % frame)
            for system in evaluated.particle_systems:
                at = np.empty(len(system.particles) * 3, dtype=np.float32)
                system.particles.foreach_get('location', at)
                lines.append('frame %d particles %s %d %s' % (frame, system.name, len(system.particles), numbers(at)))
    with bpy.context.temp_override(object=domain_object, active_object=domain_object):
        bpy.ops.fluid.free_all()
    shutil.rmtree(cache, ignore_errors=True)
    return lines


GAS = {
    'plain': {},
    'fire': {}, 'fire and smoke': {},
    'adaptive domain': dict(use_adaptive_domain=True, additional_res=4, adapt_margin=2, adapt_threshold=0.01),
    'adaptive steps': dict(use_adaptive_timesteps=True, cfl_condition=1.0, timesteps_max=6, timesteps_min=2),
    'one step': dict(use_adaptive_timesteps=False, time_scale=2.0),
    'buoyancy': dict(alpha=2.0, beta=-1.0, vorticity=0.4),
    'dissolve': dict(use_dissolve_smoke=True, dissolve_speed=10),
    'dissolve logarithmic': dict(use_dissolve_smoke=True, dissolve_speed=10, use_dissolve_smoke_log=True),
    'open borders': dict(use_collision_border_front=False, use_collision_border_top=False,
        use_collision_border_left=False),
    'noise': dict(use_noise=True, noise_scale=2, noise_strength=1.5, noise_pos_scale=2.0, noise_time_anim=0.3),
}
FIRE = dict(burning_rate=0.9, flame_smoke=1.5, flame_vorticity=0.7, flame_ignition=1.2, flame_max_temp=2.5)
for name, settings in GAS.items():
    flow = {'fire': dict(flow_type='FIRE', fuel_amount=1.3),
        'fire and smoke': dict(flow_type='BOTH', fuel_amount=0.8)}.get(name, {})
    case('gas %s' % name, lambda: baked('GAS', dict(settings, **(FIRE if flow else {})), flow))
for behaviour in ('INFLOW', 'OUTFLOW', 'GEOMETRY'):
    case('gas flow %s' % behaviour, lambda: baked('GAS', {}, dict(flow_behavior=behaviour, density=0.7, temperature=2.0,
        smoke_color=(0.9, 0.3, 0.1), subframes=2, surface_distance=1.2, volume_density=0.5, use_initial_velocity=True,
        velocity_factor=0.4, velocity_normal=0.6, velocity_coord=(0.5, 0, 1))))
OBSTACLES = {'collision': dict(effector_type='COLLISION', surface_distance=0.5), 'plane': dict(effector_type='COLLISION',
    use_plane_init=True), 'guide': dict(effector_type='GUIDE', velocity_factor=2.0, guide_mode='MAXIMUM')}
for name, settings in OBSTACLES.items():
    for kind in ('GAS', 'LIQUID'):
        case('%s obstacle %s' % (kind.lower(), name), lambda: baked(kind, {}, {}, settings))


def wind(scene, domain, flow_object):
    bpy.ops.object.effector_add(type='WIND', location=(-2, 0, 0), rotation=(0, 1.2, 0))
    bpy.context.object.field.strength, bpy.context.object.field.noise = 20, 1.5
    bpy.ops.object.effector_add(type='TURBULENCE', location=(0, 0, 1))
    bpy.context.object.field.strength = 8


def moving(scene, domain, flow_object):
    flow_object.keyframe_insert('location', frame=1)
    flow_object.location.x -= 1.2
    flow_object.location.z += 0.5
    flow_object.keyframe_insert('location', frame=FRAMES)
    flow_object.rotation_euler = (0, 1, 2)


for kind in ('GAS', 'LIQUID'):
    case('%s force fields' % kind.lower(), lambda: baked(kind, extra=wind))
    case('%s moving flow' % kind.lower(), lambda: baked(kind, {}, dict(flow_behavior='INFLOW'), extra=moving))

LIQUID = {
    'plain': {}, 'APIC': dict(simulation_method='APIC'),
    'FLIP ratio': dict(flip_ratio=0.5, particle_radius=1.3, particle_number=3, particle_randomness=0.5,
        particle_band_width=4),
    'fractions': dict(use_fractions=True, fractions_threshold=0.1, fractions_distance=0.7),
    'viscosity': dict(use_viscosity=True, viscosity_value=0.8),
    'diffusion': dict(use_diffusion=True, surface_tension=0.5, viscosity_base=2.0, viscosity_exponent=2),
    'mesh': dict(use_mesh=True, mesh_scale=2, mesh_particle_radius=1.8, mesh_smoothen_pos=2, mesh_smoothen_neg=1),
    'mesh union': dict(use_mesh=True, mesh_generator='UNION', use_speed_vectors=True),
    'spray': dict(use_spray_particles=True, use_foam_particles=True, use_bubble_particles=True,
        sndparticle_potential_min_wavecrest=0.5, sndparticle_potential_min_trappedair=1.0,
        sndparticle_sampling_trappedair=50, sndparticle_sampling_wavecrest=200),
}
for name, settings in LIQUID.items():
    case('liquid %s' % name, lambda: baked('LIQUID', settings))
for preconditioner in (12, 24, 32):
    case('gas resolution %d' % preconditioner, lambda: baked('GAS', dict(resolution_max=preconditioner)))
shutil.rmtree(folder, ignore_errors=True)
finish()
