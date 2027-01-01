"""Herunterladen aller Daten."""

from drucker_dashboard.backup import DATA_FILES, PHOTO_DIR
from drucker_dashboard.inventory import farm, jsonfile, maintenance_state, materials, spare_parts


def test_every_data_file_is_part_of_the_backup():
    paths = [
        materials.MATERIAL_STOCK_PATH,
        farm.FARM_LAYOUT_PATH,
        jsonfile.SPARE_STOCK_PATH,
        jsonfile.MAINT_LOG_PATH,
        maintenance_state.MAINT_STATE_PATH,
    ]
    for path in paths:
        assert path.replace("\\", "/").rsplit("/", 1)[1] in DATA_FILES
    assert spare_parts.SPARE_PHOTO_DIR.endswith(PHOTO_DIR)
