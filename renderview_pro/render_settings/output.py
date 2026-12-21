"""Portable frame-output template policy, without Blender or filesystem access."""

import re


def sequence_template(filepath: str, extension: str, separator: str = '_',
                      use_extension: bool = True) -> str:
    """Insert the separator before the last frame placeholder (four digits by default)."""
    if separator not in {'_', '.', ''}:
        raise ValueError('Choose underscore, dot or no frame separator')
    boundary = max(filepath.rfind('/'), filepath.rfind('\\')) + 1
    directory, name = filepath[:boundary], filepath[boundary:]
    explicit_extension = bool(extension and name.casefold().endswith(extension.casefold()))
    if explicit_extension:
        name = name[:-len(extension)]
    name = name or 'render'
    matches = list(re.finditer(r'#+', name))
    if matches:
        marker = matches[-1]
        name = name[:marker.start()].rstrip('._-') + separator + name[marker.start():]
    else:
        name = name.rstrip('._-') + separator + '####'
    if explicit_extension and not use_extension:
        name += extension
    return directory + name
