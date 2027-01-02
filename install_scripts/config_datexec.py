"""Keep menu data and compatibility copies current after a direct DAT edit."""


def onTableChange(dat, *args) -> None:
    if getattr(parent().ext, 'OpFamExt', None) is not None:
        parent().ext.OpFamExt.config.on_table_change(dat.name)
