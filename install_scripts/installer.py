"""
OpFamCreate - Core library for operator family installation in TouchDesigner.

Properties/Config management and core methods.
No UI (messageBox) - that belongs in OpFamExt.

MIT License - Based on work by Josef Pelz
"""
from __future__ import annotations
import time
import os
import re
from TDStoreTools import DependDict


ConfigManager = mod('src/config_system').ConfigManager


# RegistryHelpers.py holds the registry's copy of these; change both together.
REGISTRY_NAME = 'TDXFamRegistry'
LEGACY_REGISTRY_NAME = 'TDFamRegistry'
# Family downloads share this folder. Accept only updater registry files.
REGISTRY_FOLDER = 'TDXFam'
REGISTRY_FILE = re.compile(re.escape(REGISTRY_NAME) + r'_[vV]?(\d+(?:\.\d+)*f?)\.tox')
STAND_IN_TAG = 'LegacyCompatibility'


class OpFamCreateExt:

    def __init__(self, ownerComp, family_name, color,
                 compatible_types=None, connection_map=None,
                 operators_comp=None, operators_folder=None, dynamic_refresh=False,
                 install_location=None, node_x=0, node_y=0, expose=True):
        self.ownerComp = ownerComp

        self.Properties = DependDict({
            'family_name': family_name,
            'color': list(color) if color else [0.5, 0.5, 0.5],
            'index': 0,
            'operators_comp': operators_comp,
            'operators_folder': operators_folder,
            'folder_cache': {},
            'installed': False,
            'dynamic_refresh': dynamic_refresh,
            'compatible_types': compatible_types or [],
            'naming_convention': r'(.+)_v(\d+\.\d+\.\d+)\.tox$',
        })

        self.Config = DependDict({
            'group_mapping': {},
            'label_replacements': {},
            'os_incompatible': {},
            'settings': {},
        })

        self.connection_map = connection_map or {}
        self.install_location = install_location if install_location else op('/')
        self.node_x = node_x
        self.node_y = node_y
        self.expose = expose

        self.config = ConfigManager(self)
        self.config.ensure_tables_exist()
        self.config.sync_tables_to_config()

        self.last_install_time = 0
        self.install_cooldown = 2.0
        self.fam_registry = None
        self._registration_failed = False

        run(lambda: self._post_init(), endFrame=True, delayRef=op.TDResources)

    def _post_init(self):
        if self._register_family():
            if self.operators_folder and not self.dynamic_refresh:
                self.fam_registry.FileManager.refresh_cache(self.FamilyName.val, self.operators_folder)
            self._initialize_installer()

    def _registration_error(self, reason):
        self._registration_failed = True
        self.fam_registry = None
        if hasattr(self.ownerComp.par, 'Install'):
            self.ownerComp.par.Install = False
        self.ownerComp.clearScriptErrors(error='TDFamRegistryError*')
        self.ownerComp.addScriptError(
            f'TDFamRegistryError: {self.FamilyName.val} at {self.ownerComp.path}: {reason}. '
            'Fix the problem, then turn Install on to retry.')

    def _register_family(self):
        try:
            # A name change while disconnected cannot go through UpdateFamilyName.
            if hasattr(self.ownerComp.par, 'Family'):
                self.Properties['family_name'] = self.ownerComp.par.Family.eval()
            self.fam_registry = self._get_or_create_fam_registry()
            if not self.fam_registry:
                raise RuntimeError('Registry unavailable')
            if not (self.fam_registry.RegisterFamily(self.ownerComp) and
                    self.fam_registry.ValidateFamilyOwner(self.FamilyName.val, self.ownerComp)):
                owner = self.fam_registry.RegisteredFams.get(self.FamilyName.val)
                if owner:
                    raise RuntimeError(f'Already registered at {owner.path}')
                raise RuntimeError('Registry rejected registration')
        except Exception as e:
            self._registration_error(e)
            return False

        self._registration_failed = False
        self.ownerComp.clearScriptErrors(error='TDFamRegistryError*')
        return True

    # region Properties

    @property
    def FamilyName(self):
        return self.Properties.getDependency('family_name')

    @property
    def color(self):
        return self.Properties['color']

    @color.setter
    def color(self, value):
        self.Properties['color'] = list(value) if value else [0.5, 0.5, 0.5]

    @property
    def operators_comp(self):
        return self.Properties['operators_comp']

    @operators_comp.setter
    def operators_comp(self, value):
        self.Properties['operators_comp'] = value

    @property
    def operators_folder(self):
        return self.Properties['operators_folder']

    @operators_folder.setter
    def operators_folder(self, value):
        self.Properties['operators_folder'] = value

    @property
    def dynamic_refresh(self):
        return self.Properties['dynamic_refresh']

    @dynamic_refresh.setter
    def dynamic_refresh(self, value):
        self.Properties['dynamic_refresh'] = value

    @property
    def compatible_types(self):
        return self.Properties['compatible_types']

    @compatible_types.setter
    def compatible_types(self, value):
        self.Properties['compatible_types'] = value or []

    @property
    def naming_convention(self):
        return self.Properties['naming_convention']

    @naming_convention.setter
    def naming_convention(self, value):
        self.Properties['naming_convention'] = value

    @property
    def FolderCache(self):
        return self.Properties.getDependency('folder_cache')

    # endregion

    # region Initialization

    def _initialize_installer(self):
        self.ownerComp.expose = self.expose

        if self.ownerComp.par.Install.eval():
            if not self.fam_registry.IsFamilyInstalled(self.FamilyName.val):
                current_time = time.time()
                if current_time - self.last_install_time >= self.install_cooldown:
                    self._do_install()

        return (True, None)

    def _get_or_create_fam_registry(self, force=False):

        sys = op('/sys')
        sys_registry = sys.op(REGISTRY_NAME)
        if sys_registry and STAND_IN_TAG in sys_registry.tags:
            sys_registry = None

        internal = self.ownerComp.op('internal_pars')
        if internal and not force:
            force = internal.par.Force.eval()

        # Global File Registry
        global_file_registry_folder = app.userPaletteFolder + '/' + REGISTRY_FOLDER
        folder_exists = tdu.FileInfo(global_file_registry_folder).exists

        # registries saved by the updater, named TDXFamRegistry_<version>.tox
        reg_file_path = None
        if folder_exists:
            reg_file_path = self._check_version_filesystem(os.listdir(global_file_registry_folder),
                                                           global_file_registry_folder)

        keep = sys_registry and not force and self._check_version(sys_registry) and not reg_file_path
        registry = sys_registry if keep else None
        previous_registered_fams = {}
        previous_installed_fams = {}
        previous_shortcuts = []
        displaced = []
        shortcut = getattr(op, 'FAMREGISTRY', None)
        for source in (sys.op(REGISTRY_NAME), sys.op(LEGACY_REGISTRY_NAME), sys.op('OpFamRegistry'), shortcut):
            if not source or source == registry or source in displaced:
                continue
            if STAND_IN_TAG in source.tags and source != shortcut:
                if source.name == REGISTRY_NAME:
                    displaced.append(source)
                continue
            # A failed read must abort replacement before any destruction.
            if hasattr(source, 'GetFamilySnapshot'):
                registered, installed = source.GetFamilySnapshot()
            else:
                registered, installed = dict(source.RegisteredFams), dict(source.InstalledFams)
            for name, owner in registered.items():
                if not owner or not owner.valid:
                    continue
                current = previous_registered_fams.get(name)
                if registry:
                    current = registry.RegisteredFams.get(name, current)
                if current and current != owner:
                    raise RuntimeError(f'Conflicting registry owners for {name}: {current.path} and {owner.path}')
                previous_registered_fams[name] = owner
            previous_installed_fams.update(installed)
            previous_shortcuts.append(source.storage.get('ShortcutDict') or {})
            displaced.append(source)

        registry = self._ensure_registry_pair(registry, reg_file_path, displaced)
        if not displaced:
            return registry
        self._carry_shortcuts(registry, previous_shortcuts)
        if hasattr(registry, 'RestoreFamilies'):
            registry.RestoreFamilies((previous_registered_fams, previous_installed_fams))
            return registry

        # Older registry templates only expose the individual operations.
        for name, family in previous_registered_fams.items():
            family.ext.OpFamExt.fam_registry = registry
            if name not in registry.RegisteredFams:
                registry.RegisterFamily(family)
        for name, family in previous_installed_fams.items():
            if family and family.valid and name not in registry.InstalledFams:
                registry.InstallFamily(family)
        return registry

    def _carry_shortcuts(self, registry, shortcut_dicts):
        """Keep the shortcut mappings stored on the registries being replaced."""
        merged = {}
        for shortcuts in [registry.storage.get('ShortcutDict') or {}] + shortcut_dicts:
            for key, mappings in shortcuts.items():
                merged.setdefault(key, {}).update(mappings)
        if not merged:
            return
        registry.store('ShortcutDict', merged)
        manager = getattr(registry, 'ShortcutManager', None)
        if manager:
            manager.restore()

    def _registry_template(self):
        return self.ownerComp.op(REGISTRY_NAME) or self.ownerComp.op(LEGACY_REGISTRY_NAME)

    def _claim_shortcut(self, registry):
        """RegistryHelpers.claim_shortcut, for registries that predate it."""
        while (holder := getattr(op, 'FAMREGISTRY', None)) and holder != registry:
            debug(f'Releasing op.FAMREGISTRY from {holder.path}')
            holder.par.opshortcut = ''
            if getattr(op, 'FAMREGISTRY', None) == holder:
                raise RuntimeError(f'{holder.path} did not release op.FAMREGISTRY')
        registry.par.opshortcut = 'FAMREGISTRY'
        if getattr(op, 'FAMREGISTRY', None) != registry:
            raise RuntimeError(f'{registry.path} could not claim op.FAMREGISTRY')

    def _ensure_registry_pair(self, registry, reg_file_path, displaced):
        """Publish the shortcut only after the legacy path is ready."""
        sys = op('/sys')
        legacy = sys.op(LEGACY_REGISTRY_NAME)
        template = self._registry_template()
        stand_in = None
        created = None
        try:
            if not registry:
                name = REGISTRY_NAME + '_new'
                if reg_file_path:
                    created = sys.create(baseCOMP, name)
                    created.par.externaltox = reg_file_path
                    created.par.reinitnet.pulse()
                elif template:
                    created = sys.copy(template, name=name)
                if not created:
                    raise RuntimeError('Registry template unavailable')
                created.par.opshortcut = ''
                created.allowCooking = True
                if not hasattr(created, 'RegisterFamily'):
                    raise RuntimeError('Registry extension unavailable')
                registry = created
                registry.nodeX = sys.op('TDDialogs').nodeX
                registry.nodeY = sys.op('TDDialogs').nodeY - 200

            has_stand_in = legacy and STAND_IN_TAG in legacy.tags and legacy not in displaced
            if not has_stand_in:
                # A palette or live registry may predate the stand-in builder.
                for bundle in (registry, template):
                    helpers = bundle.op('RegistryHelpers') if bundle else None
                    if helpers and hasattr(helpers.module, 'build_stand_in'):
                        stand_in = helpers.module.build_stand_in(bundle)
                        break
                if not stand_in:
                    raise RuntimeError('No registry that can build the legacy stand-in available')
        except Exception:
            for comp in (created, stand_in):
                if comp and comp.valid:
                    comp.destroy()
            raise

        for source in displaced:
            if source.parent() == sys and source.name in (REGISTRY_NAME, LEGACY_REGISTRY_NAME, 'OpFamRegistry'):
                source.destroy()
            else:
                source.par.opshortcut = ''
        if stand_in:
            stand_in.name = LEGACY_REGISTRY_NAME
        if registry.name != REGISTRY_NAME:
            registry.name = REGISTRY_NAME
        self._claim_shortcut(registry)
        return registry

    def _check_version(self, comp_check_against):
        """
        Compare version of existing registry with template version.

        Args:
            comp_check_against: The existing registry component to check

        Returns:
            bool: True if existing version >= template version (keep existing),
                  False if template version is greater (should update)
        """

        def _parse_version(ver_string):
            """
            Parse version string to tuple for comparison.

            Args:
                ver_string: Version string like "1.2.3" or "v1.2.3"

            Returns:
                tuple: (1, 2, 3) or None if invalid
            """
            if not ver_string:
                return None
            try:
                ver_string = ver_string.lstrip('vV').removesuffix('f')
                return tuple(int(x) for x in ver_string.split('.'))
            except:
                return None
            
        template = self._registry_template()
        if not template:
            return True  # No template, keep existing

        # Get existing version
        existing_version = None
        if hasattr(comp_check_against.par, 'Version'):
            existing_version = _parse_version(str(comp_check_against.par.Version.eval()))

        # Get template version
        template_version = None
        if hasattr(template.par, 'Version'):
            template_version = _parse_version(str(template.par.Version.eval()))

        # If existing has no version but template does, force overwrite
        if existing_version is None and template_version is not None:
            return False

        # If template has no version, keep existing
        if template_version is None:
            return True

        # An older bundle never replaces a newer registry, so there is nothing to ask.
        if existing_version[0] > template_version[0]:
            return True

        # A newer major version replaces the registry only after the user agrees.
        if existing_version[0] != template_version[0]:
            existing_str = '.'.join(str(x) for x in existing_version)
            template_str = '.'.join(str(x) for x in template_version)
            choice = ui.messageBox(
                'Major Version Change',
                f'Registry major version change detected.\n\nExisting: v{existing_str}\nNew: v{template_str}\n\nProceed with update?',
                buttons=['Update', 'Keep Existing']
            )
            return choice != 0  # 0 = Update (return False), 1 = Keep Existing (return True)

        # Keep existing if version is >= template version
        return existing_version >= template_version

    def _check_version_filesystem(self, existing_files, folder):
        """
        Check if a cached registry is newer than both the live and bundled registries.

        Only names matching REGISTRY_FILE count, e.g. 'TDXFamRegistry_1.1.0.tox'; every
        other file in the folder is ignored.

        Args:
            existing_files: List of filenames (str) in the folder
            folder: Directory path containing the files (used to build the return path)

        Returns:
            str or None: Full path to the newest eligible registry, otherwise None
        """
        def _parse_version(ver_string):
            if not ver_string:
                return None
            try:
                # The updater names forced updates like '2.0.0f'.
                return tuple(int(x) for x in ver_string.lstrip('vV').removesuffix('f').split('.'))
            except (ValueError, AttributeError):
                return None

        # A legacy registry may already hold the shortcut. Its lower version
        # must not let an intermediate cache file displace a newer bundle.
        current_version = None
        for registry in (getattr(op, 'FAMREGISTRY', None), self._registry_template()):
            if registry and hasattr(registry.par, 'Version'):
                version = _parse_version(str(registry.par.Version.eval()))
                if version and (current_version is None or version > current_version):
                    current_version = version

        if not current_version:
            return None

        best_version = None
        best_fname = None
        for fname in existing_files:
            match = REGISTRY_FILE.fullmatch(fname)
            ver = _parse_version(match.group(1)) if match else None
            if ver and (best_version is None or ver > best_version):
                best_version = ver
                best_fname = fname

        if best_version is None or best_version <= current_version:
            return None

        return folder + '/' + best_fname


    # endregion

    # region Core

    def _refresh_registry_ref(self):
        """Update stale fam_registry reference after a live registry swap."""
        if self._registration_failed:
            return
        if not self.fam_registry or not self.fam_registry.valid:
            self.fam_registry = op.FAMREGISTRY if hasattr(op, 'FAMREGISTRY') else None

    def _do_install(self):
        self._refresh_registry_ref()
        if (self._registration_failed or not self.fam_registry or
                not self.fam_registry.ValidateFamilyOwner(self.FamilyName.val, self.ownerComp)):
            if not self._register_family():
                return
            self.ownerComp.expose = self.expose
        self.last_install_time = time.time()

        if self.operators_folder:
            self.fam_registry.FileManager.refresh_cache(self.FamilyName.val, self.operators_folder)

        if not self.fam_registry.InstallFamily(self.ownerComp):
            owner = self.fam_registry.RegisteredFams.get(self.FamilyName.val)
            self._registration_error(f'Install rejected by {self.fam_registry.path}' +
                                     (f', registered owner is {owner.path}' if owner else ', family is unregistered'))
            return

        op_fam = self.ownerComp.op('OP_fam')

        # Force recook fam_create after install
        fam_create = self.ownerComp.op('fam_create')
        if fam_create:
            run('args[0].cook(force=True)', fam_create, delayFrames=1, delayRef=op.TDResources)

    def _do_uninstall(self):
        self._refresh_registry_ref()
        if not self.fam_registry:
            return
        if not self.fam_registry.UninstallFamily(self.ownerComp):
            # Registry rejected uninstall (not our install). Don't flip par state.
            return

    def _tag_operators(self, pattern='suffix'):
        self.fam_registry.TagManager.tag_operators(self.FamilyName.val, pattern)

    def _get_operator_source(self, lookup_name):
        return self.fam_registry.FileManager.get_operator_source(
            self.FamilyName.val, lookup_name
        )

    def _get_operators(self):
        if not self.fam_registry:
            return None
        return self.fam_registry.GetMasterOps(self.FamilyName.val)

    def _refresh_folder(self):
        self._refresh_registry_ref()
        if not self.fam_registry:
            return
        self.fam_registry.FileManager.refresh_cache(self.FamilyName.val, self.operators_folder)

        fam_create = self.ownerComp.op('fam_create')
        if fam_create:
            fam_create.cook(force=True)

    def _create_opcomp(self, name='custom_operators'):
        ui.undo.startBlock('Create Operators COMP')

        parent_comp = self.ownerComp.parent()

        final_name = name
        version = 1
        while parent_comp.op(final_name):
            version += 1
            final_name = f"{name}{version}"

        ops_comp = parent_comp.create(baseCOMP, final_name)
        ops_comp.nodeX = self.ownerComp.nodeX + 250
        ops_comp.nodeY = self.ownerComp.nodeY
        ops_comp.allowCooking = False

        existing_opcomp = None
        if hasattr(self.ownerComp.par, 'Opcomp'):
            existing_opcomp = self.ownerComp.par.Opcomp.eval()

        ui.undo.endBlock()
        return (ops_comp, existing_opcomp)

    def _self_destroy(self):
        self.ownerComp.destroy()

    # endregion

    # region Config

    def _import_config(self, source):
        return self.config.import_config(source)

    def _export_config(self, path=None):
        return self.config.export_config(path)

    # endregion

    # region Stubs

    def _find_family_operators(self, scope=None, include_stubs=True, type=None):
        return self.fam_registry.FindOps(self.FamilyName.val, network=scope, include_stubs=include_stubs, type=type)

    def _find_stubs(self, scope=None):
        return self.fam_registry.StubManager.find_stubs(self.FamilyName.val, scope)

    def _create_stub(self, comp):
        if isinstance(comp, str):
            comp = op(comp)
        if not comp:
            return None

        ui.undo.startBlock(f'Create Stub for {comp.name}')
        stub = self.fam_registry.StubManager.create_stub(self.FamilyName.val, comp)
        ui.undo.endBlock()

        return stub

    def _replace_stub(self, stub):
        if isinstance(stub, str):
            stub = op(stub)
        if not stub:
            return None

        ui.undo.startBlock(f'Replace Stub {stub.name}')
        new_comp = self.fam_registry.StubManager.replace_stub(self.FamilyName.val, stub)
        ui.undo.endBlock()

        return new_comp

    def _create_stubs_batch(self, operators):
        return self.fam_registry.StubManager.create_stubs_batch(self.FamilyName.val, operators)

    def _replace_stubs_batch(self, stubs):
        return self.fam_registry.StubManager.replace_stubs_batch(self.FamilyName.val, stubs)

    # endregion

    # region Updates

    def _analyze_for_update(self, operators):
        return self.fam_registry.UpdateManager.analyze_operators(self.FamilyName.val, operators)

    def _update_operator(self, comp):
        if isinstance(comp, str):
            comp = op(comp)
        if not comp:
            return (False, "No operator specified")

        return self.fam_registry.UpdateManager.update_operator(self.FamilyName.val, comp)

    def _update_batch(self, operators):
        return self.fam_registry.UpdateManager.update_batch(self.FamilyName.val, operators)

    # endregion
