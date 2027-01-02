# me - this DAT
# scriptOp - the OP which is cooking
# CUSTOM CODESCRIPT CALLBACK 
# press 'Setup Parameters' in the OP to call this function to re-create the parameters.
def setupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Operators')
    p = page.appendInt('Rows', label='Rows')
    p = page.appendToggle('Append', label='Append Nodes')
    p = page.appendStr('Compatible', label='Compatible OPs')
    p = page.appendStr('Search',label='Search String')
    p = page.appendStr('Source',label='Source')
    p = page.appendStr('Connectto',label='Connect To')
    p = page.appendToggle('All',label='Display All')
    p = page.appendToggle('Experimental',label='Display Experimental')
    p = page.appendStr('Limitcustom', label='Limit Custom')
    return

# called whenever custom pulse parameter is pushed
def onPulse(par):
    return

import re

def wire_filter(scriptOp, registry, family, rows, connectTo):
    """The operators onFilterMenu lets through for the wire being dragged, or None for all of them."""
    # The dialog keeps the wire in its variables. Reading the table cooks this menu again for another wire.
    variables = scriptOp.parent(2).op('local/set_variables')
    source, path = (str(variables[name, 1] or '') for name in ('source', 'nodepath'))
    if source not in ('input', 'output'):
        return None
    dragged = op(path) if path else None
    types = [rows[i, 'opType'].val[:-len(family)] for i in range(1, rows.numRows) if rows[i, 'name'].val]
    answer = registry.CallHook(family, '_FilterMenu', source, connectTo, dragged, types)
    if not isinstance(answer, (list, tuple, set)):
        return None
    return {str(name).lower().replace(' ', '_') for name in answer}

def cook(scriptOp):
    # Get current family
    if not scriptOp.inputs[0]:
        scriptOp.clear()
        return
    currFamily = scriptOp.inputs[0][0,0].val

    # Get Registry
    registry = getattr(op, 'FAMREGISTRY', None)
    if not registry:
        scriptOp.copy(scriptOp.inputs[0])
        return

    # Check if this family is one of ours. On TD's tabs, pass the current family
    # through to TD's families DAT; nodetable/opfam_switch (GlobalUIInjector)
    # picks which of the two the node table shows.
    installer = registry.InstalledFams.get(currFamily)
    if not installer:
        scriptOp.copy(scriptOp.inputs[0])
        return

    familyOps = installer.op('OP_fam') if installer else None
    if not familyOps or familyOps.numRows < 2 or familyOps.numCols == 0:
        scriptOp.copy(scriptOp.inputs[0])
        return

    col_names_pre = [familyOps[0, c].val for c in range(familyOps.numCols)]
    if 'name' not in col_names_pre or 'label' not in col_names_pre or 'type' not in col_names_pre:
        scriptOp.copy(scriptOp.inputs[0])
        return

    # Original processing code starts here
    scriptOp.clear()
    scriptOp.appendRow(['name','label','type','subtype','mininputs','maxinputs','ordering','level','lictype','os','score','family','opType'])
    append = scriptOp.par.Append
    searchString = scriptOp.par.Search.eval().lower().strip()
    source = scriptOp.par.Source.eval()
    connectTo = scriptOp.par.Connectto.eval()
    license = licences.type
    tableRows = scriptOp.par.Rows
    search_words_dict = registry.FileManager.GetSearchWords(currFamily)
    fitting = wire_filter(scriptOp, registry, currFamily, familyOps, connectTo)

    if not connectTo:
        connectTo = 'Bla'

    if not append:
        compatible = ['x']
    else:
        compatible = [i.split(':')[0] for i in scriptOp.par.Compatible.eval().split(' ')]

    allNodes = []
    if currFamily == 'Custom':
        limitCustom = scriptOp.par.Limitcustom.eval()
        connectTo = op('/ui/dialogs/menu_op/connectto')[0,0]
        if limitCustom != '*':
            if connectTo != None:
                allFamilies = [connectTo.val]
            else:
                allFamilies = [limitCustom.split(' ')[0]]
        else:
            allFamilies = families.keys()
    else:
        allFamilies = [currFamily]


    for family in allFamilies:
        if family == currFamily:  # Replace the hardcoded LOP check
            familyOps = installer.op('OP_fam')

            # Guard: check OP_fam has proper structure before processing
            if not familyOps or familyOps.numRows < 2 or familyOps.numCols == 0:
                continue

            # Check required columns exist
            col_names = [familyOps[0, c].val for c in range(familyOps.numCols)]
            if 'name' not in col_names or 'label' not in col_names or 'type' not in col_names:
                continue
            
            info = installer.par['Infocomp']
            config_owner = (info.eval() if info is not None and info.style == 'COMP' and installer.op('TDXFamRegistry') else None) or installer
            group_table = config_owner.op('group_mapping') or installer.op('group_mapping')

            # Set up OS compatibility and exclude table
            import platform
            current_os = 'windows' if platform.system().lower() == 'windows' else 'mac'
            # The family's own flags (family_info) and each operator's (OpInfo). The table can turn a platform off too.
            family_os, own_os = registry.FileManager.GetOsCompatible(currFamily)
            os_table = config_owner.op('os_incompatible') or installer.op('os_incompatible')
            os_values = {}
            exclude_values = {}
            if os_table:
                # Use column 1 for Windows, column 2 for Mac, column 3 for exclude
                os_col_index = 1 if current_os == 'windows' else 2

                # Build the OS values and exclude dictionaries
                for row in os_table.rows()[1:]:
                    if row[0].val:  # Make sure operator name exists
                        op_name = str(row[0].val).lower().replace(' ', '_')
                        os_compat = str(row[os_col_index].val) if os_col_index < len(row) else '1'
                        os_values[op_name] = os_compat
                        # Get exclude flag (column 3)
                        exclude_flag = str(row[3].val) if len(row) > 3 else '0'
                        exclude_values[op_name] = exclude_flag

            # Get exclude_behavior, show_ungrouped, and ungrouped_label from settings
            settings = config_owner.op('settings') or installer.op('settings')
            exclude_behavior = settings['exclude_behavior', 1].val if settings and settings.row('exclude_behavior') else 'hide'
            show_ungrouped = settings['show_ungrouped', 1].val if settings and settings.row('show_ungrouped') else '1'
            ungrouped_label = settings['ungrouped_label', 1].val if settings and settings.row('ungrouped_label') else 'Other'

            # Build group_index from defLabel rows in familyOps
            # fam_create_callback already computed groups (including folder categories)
            group_index = {}
            group_order = []
            current_group = ''
            for i in range(1, familyOps.numRows):
                name_val = familyOps[i, 'name'].val
                type_val = familyOps[i, 'type'].val
                if not name_val and type_val.endswith('defLabel'):
                    current_group = familyOps[i, 'label'].val
                    if current_group and current_group not in group_order:
                        group_order.append(current_group)
                    continue
                if name_val:
                    group_index[name_val.lower()] = current_group
                    normalized = name_val.lower().replace(' ', '_')
                    group_index[normalized] = current_group

            has_groups = any(g for g in group_index.values() if g)

            # Group nodes by their group
            grouped_nodes = {}
            for i in range(1, familyOps.numRows):
                type = familyOps[i,'name'].val
                if not type:
                    continue

                normalized_type = type.lower().replace(' ', '_')

                is_excluded = exclude_values.get(normalized_type, '0') == '1'
                if is_excluded and exclude_behavior == 'hide':
                    continue

                label = familyOps[i,'label'].val
                isFilter = familyOps[i,'type'].val == f'layouts/{currFamily}/defFilter'
                _fc = installer.Properties.get('folder_cache', {})
                _entry = _fc.get(normalized_type) or _fc.get(type.lower())
                _manifest_is_filter = ((_entry or {}).get('manifest') or {}).get('OpInfo', {}).get('isFilter')
                if _manifest_is_filter is not None:
                    isFilter = bool(_manifest_is_filter)

                os_compat = os_values.get(normalized_type, '1')
                own_type = str(familyOps[i, 'opType']).lower()[:-len(currFamily)]
                if not own_os.get(own_type, family_os)[current_os]:
                    os_compat = '0'

                if has_groups:
                    group_name = group_index.get(type.lower()) or group_index.get(normalized_type)
                    if not group_name:
                        if show_ungrouped != '1':
                            continue
                        group_name = ungrouped_label
                else:
                    group_name = ''

                if (fitting is not None or 'x' in compatible or type in compatible
                        or (connectTo == 'DAT' and currFamily == familyOps)):
                    node = {}
                    node['nodeName'] = type
                    node['nodeLabel'] = label
                    node['opType'] = familyOps[i,'opType']
                    node['score'] = 0
                    node['os'] = os_compat  # Add OS compatibility

                    # Look up extra search words by op_type (opType column = op_type + fam_name).
                    op_type_full = str(node['opType']).lower()
                    op_type_key = op_type_full.replace(currFamily.lower(), '')
                    extra_words = search_words_dict.get(op_type_key, [])
                    search_word_match = bool(searchString) and any(
                        w == searchString or w.startswith(searchString) for w in extra_words
                    )

                    # Matching and scoring follow TD's own node table builder
                    # (nodetable/script1_callbacks, TD 2025), with the row's
                    # opType (e.g. 'opsequencerFNS') standing in for TD's OPType.
                    type_lower = type.lower()
                    label_lower = label.lower()
                    type_family = f'{type_lower} {family.lower()}'
                    label_family = f'{label_lower} {family.lower()}'
                    if (not len(searchString) or searchString in type_lower or searchString in label_lower
                            or searchString in op_type_full or searchString in type_family
                            or searchString in label_family or search_word_match):
                        node['score'] = 0
                        labelByCapital = re.findall('[A-Z][^A-Z]*', familyOps[i,'label'].val)
                        if label_lower == searchString:
                            node['score'] = 5
                        elif (op_type_full.startswith(searchString) or type_family.startswith(searchString)
                                or label_family.startswith(searchString)):
                            node['score'] = 4.5
                        elif type_lower == searchString:
                            node['score'] = 4
                        elif label_lower.startswith(searchString):
                            node['score'] = 3
                        elif searchString in label_lower.split(' '):
                            node['score'] = 2
                        elif any([s.startswith(searchString) for s in label_lower.split(' ')]):
                            node['score'] = 2
                        elif any([s.lower().startswith(searchString) for s in labelByCapital]):
                            node['score'] = 2
                        elif search_word_match:
                            node['score'] = 2
                        if node['score'] > 0:
                            opType = ['defGenerator','defFilter'][isFilter]
                        else:
                            opType = ['defGeneratorDisable','defFilterDisable'][isFilter]
                    else:
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]
                    if source == 'output' and not isFilter and familyOps[i,'maxInputs'] == 0 and currFamily == connectTo:
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]
                    if familyOps[i,'licenseType'] == 'Pro' and 'Pro' not in license:
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]
                    elif familyOps[i,'licenseType'] == 'Commercial' and 'Non-Commercial' in license:
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]

                    # Check OS compatibility - if not supported, disable the operator
                    if os_compat == '0':
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]

                    # Check exclude with disable behavior
                    if is_excluded and exclude_behavior == 'disable':
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]

                    # Grey out what doesn't fit the wire. Without a score Enter skips it too.
                    if fitting is not None and normalized_type not in fitting and op_type_full[:-len(currFamily)] not in fitting:
                        opType = ['defGeneratorDisable','defFilterDisable'][isFilter]
                        node['score'] = 0

                    node['isFilter'] = 'layouts/{0}/{1}'.format(family,opType)
                    node['subType'] = 2
                    node['minInputs'] = familyOps[i,'mininputs']
                    node['maxInputs'] = familyOps[i,'maxinputs']
                    node['visibility'] = 1
                    node['ordered'] = True
                    node['supported'] = 1
                    node['licLevel'] = familyOps[i,'lictype']
                    node['custom'] = False
                    node['family'] = family
                    node['group'] = group_name

                    if scriptOp.par.Experimental.eval():
                        if group_name not in grouped_nodes:
                            grouped_nodes[group_name] = []
                        grouped_nodes[group_name].append(node)
                    elif node['visibility'] < 2 and scriptOp.par.All.eval():	
                        if group_name not in grouped_nodes:
                            grouped_nodes[group_name] = []
                        grouped_nodes[group_name].append(node)
                    elif node['visibility'] < 1 and not scriptOp.par.All.eval():
                        if group_name not in grouped_nodes:
                            grouped_nodes[group_name] = []
                        grouped_nodes[group_name].append(node)
            # group_order already built from defLabel rows above
            custom_order = {}
            group_mapping_order = []
            if group_table:
                for col in range(group_table.numCols):
                    grp = group_table[0, col].val
                    if grp:
                        group_mapping_order.append(grp)
                    custom_order[grp] = {}
                    for row in range(1, group_table.numRows):
                        op_name = group_table[row, col].val
                        if op_name:
                            custom_order[grp][op_name.lower()] = row

            # Get sort method from settings table
            sort_method = settings['sort_within_group', 1].val if settings and settings.row('sort_within_group') else 'alphabetical'

            # Sort groups: group_mapping column order first, then defLabel order, then alphabetical
            def group_sort_key(name):
                if group_mapping_order and name in group_mapping_order:
                    return (0, group_mapping_order.index(name))
                if name in group_order:
                    return (1, group_order.index(name))
                return (2, name.lower())

            sorted_groups = sorted(grouped_nodes.keys(), key=group_sort_key)

            # Sort groups and append to scriptOp
            for group_name in sorted_groups:
                # Add group header (skip if empty)
                if group_name:
                    scriptOp.appendRow(['', group_name, f'layouts/{family}/defLabel'])

                # Sort nodes within group based on settings
                if sort_method == 'alphabetical':
                    nodes = sorted(grouped_nodes[group_name], key=lambda k: k['nodeLabel'].lower())
                elif sort_method == 'by_name':
                    nodes = sorted(grouped_nodes[group_name], key=lambda k: k['nodeName'].lower())
                elif sort_method == 'custom':
                    # Sort by row order in group_mapping table
                    grp_order = custom_order.get(group_name, {})
                    nodes = sorted(grouped_nodes[group_name],
                                   key=lambda k: grp_order.get(k['nodeName'].lower(), 999))
                else:
                    # Default to alphabetical
                    nodes = sorted(grouped_nodes[group_name], key=lambda k: k['nodeLabel'].lower())
                
                # Add all nodes in this group
                for node in nodes:
                    scriptOp.appendRow([node['nodeName'], node['nodeLabel'], node['isFilter'], 
                                      node['subType'], node['minInputs'], node['maxInputs'],
                                      node['ordered'], node['visibility'], node['licLevel'],
                                      node['os'], node['score'], node['family'], node['opType']])
                
                # Add empty rows to complete the column of 28
                num_nodes = len(nodes) + 1  # +1 for the group header
                if num_nodes < 28:
                    empty_rows_needed = 28 - num_nodes
                    for _ in range(empty_rows_needed):
                        scriptOp.appendRow()

        else:
            for i in families[family]: #loop over all ops of family
                if 'x' in compatible or i.type in compatible:
                    node = {}
                    node['nodeName'] = i.type 
                    node['nodeLabel'] = i.label
                    node['opType'] = i.OPType
                    node['score'] = 0

                    if not len(searchString) or searchString in i.type.lower() or searchString in i.label.lower():
                        node['score'] = 0
                        labelByCapital = re.findall('[A-Z][^A-Z]*', i.label)
                        if i.label.lower() == searchString:
                            node['score'] = 5
                        elif i.type.lower() == searchString:
                            node['score'] = 4
                        elif i.label.lower().startswith(searchString):
                            node['score'] = 3
                        elif searchString in i.label.lower().split(' '):
                            node['score'] = 2
                        elif any([s.lower().startswith(searchString) for s in labelByCapital]):
                            node['score'] = 2
                        if node['score'] > 0:
                            opType = ['defGenerator','defFilter'][i.isFilter]
                        else:
                            opType = ['defGeneratorDisable','defFilterDisable'][i.isFilter]
                    else:
                        opType = ['defGeneratorDisable','defFilterDisable'][i.isFilter]
                    if i.supported == 0:
                        opType = ['defGeneratorDisable','defFilterDisable'][i.isFilter]
                    elif source == 'output' and not i.isFilter and i.maxInputs == 0 and currFamily == connectTo:
                        opType = ['defGeneratorDisable','defFilterDisable'][i.isFilter]
                    if i.licenseType == 'Pro' and 'Pro' not in license:
                        opType = ['defGeneratorDisable','defFilterDisable'][i.isFilter]
                    elif i.licenseType == 'Commercial' and 'Non-Commercial' in license:
                        opType = ['defGeneratorDisable','defFilterDisable'][i.isFilter]


                    node['isFilter'] = 'layouts/{0}/{1}'.format(family,opType)
                    node['subType'] = getSubType(i.subType)
                    node['minInputs'] = i.minInputs
                    node['maxInputs'] = i.maxInputs
                    node['visibility'] = i.visibleLevel
                    node['ordered'] = i.isMultiInputs
                    node['supported'] = i.supported
                    node['licLevel'] = i.licenseType
                    node['custom'] = i.isCustom
                    node['family'] = family
                    if scriptOp.par.Experimental.eval():
                        allNodes.append(node)
                    elif i.visibleLevel < 2 and scriptOp.par.All.eval():	
                        allNodes.append(node)
                    elif i.visibleLevel < 1 and not scriptOp.par.All.eval():
                        allNodes.append(node)

    if currFamily == 'COMP':
        heading = [['','3D Objects','layouts/COMP/defLabel'],['','Panels','layouts/COMP/defLabel'],['','Other','layouts/COMP/defLabel'],['','Dynamics','layouts/COMP/defLabel']]
        sortedList = sorted(allNodes, key=lambda k: k['subType'])
        count = 0
        currSubType = -1

        for i in sortedList:
            if i['subType'] != currSubType:
                if count > 0:
                    addRows = tableRows-(count%tableRows)
                    for j in range(addRows):
                        scriptOp.appendRow()
                
                currSubType = i['subType']
                scriptOp.appendRow(heading[currSubType])
                count = 1
            scriptOp.appendRow([i['nodeName'],i['nodeLabel'],i['isFilter'],i['subType'],i['minInputs'],i['maxInputs'],i['ordered'],i['visibility'],i['licLevel'],i['supported'],i['score'],i['family'],i['opType']])
            count += 1
        addRows = tableRows-(count%tableRows)

    elif currFamily == 'Custom':
        sortedList = sorted(allNodes, key=lambda k: k['nodeLabel'].lower())
        for i in sortedList:
            if i['custom']:
                scriptOp.appendRow([i['nodeName'],i['nodeLabel'],i['isFilter'],i['subType'],i['minInputs'],i['maxInputs'],i['ordered'],i['visibility'],i['licLevel'],i['supported'],i['score'],i['family'],i['opType']])
        addRows = tableRows-(len(sortedList)%tableRows)

    else:
        sortedList = sorted(allNodes, key=lambda k: k['nodeLabel'].lower())
        for i in sortedList:
            if not i['custom']:
                scriptOp.appendRow([i['nodeName'],i['nodeLabel'],i['isFilter'],i['subType'],i['minInputs'],i['maxInputs'],i['ordered'],i['visibility'],i['licLevel'],i['supported'],i['score'],i['family'],i['opType']])
        addRows = tableRows-(len(sortedList)%tableRows)
    for i in range(addRows):
        scriptOp.appendRow()

    return

def getSubType(subType):
    if subType == 'object':
        return 0
    elif subType == 'panel':
        return 1
    elif subType == 'dynamics':
        return 3
    else:
        return 2
