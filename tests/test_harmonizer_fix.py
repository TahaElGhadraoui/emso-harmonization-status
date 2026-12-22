from emso_metadata_harmonizer.metadata.emso import EmsoMetadata


def test_commas_in_official_labels_are_written_as_semicolons():
    emso = EmsoMetadata.__new__(EmsoMetadata)  # without downloading the vocabularies
    known = {"Apogee Instruments- Inc."}  # how the harmonizer stores "Apogee Instruments, Inc."
    emso.vocab_contains = lambda vocab, column, value: value in known
    assert emso.vocab_has_label("L35", "prefLabel", "Apogee Instruments; Inc.")
    assert emso.vocab_has_label("L35", "prefLabel", "Apogee Instruments- Inc.")
    assert not emso.vocab_has_label("L35", "prefLabel", "Apogee Instruments, Inc.")
