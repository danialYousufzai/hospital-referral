"""Hospital directory facts and referral-routing rules."""

from fol_core import FOLKnowledgeBase, atom


def build_hospital_kb() -> FOLKnowledgeBase:
    kb = FOLKnowledgeBase()

    facts = [
        # Departments and service names.
        atom("Department", "Cardiology"),
        atom("Department", "Neurology"),
        atom("Department", "Radiology"),
        atom("Department", "Pulmonology"),
        atom("Service", "Echocardiography"),
        atom("Service", "StressEchocardiography"),
        atom("Service", "NeuroImaging"),
        atom("Service", "PulmonaryFunctionTest"),
        # Sub-specialty hierarchy and department service offerings.
        atom("SubSpecialtyOf", "StressEchocardiography", "Echocardiography"),
        atom("SubSpecialtyOf", "FunctionalMRI", "NeuroImaging"),
        atom("OffersService", "Cardiology", "Echocardiography"),
        atom("OffersService", "Cardiology", "StressEchocardiography"),
        atom("OffersService", "Neurology", "NeuroImaging"),
        atom("OffersService", "Radiology", "NeuroImaging"),
        atom("OffersService", "Pulmonology", "PulmonaryFunctionTest"),
        # Either MRI can satisfy the service's equipment requirement, but only
        # Radiology's scanner is operational.
        atom("RequiresEquipment", "Echocardiography", "Echocardiograph"),
        atom("RequiresEquipment", "StressEchocardiography", "Echocardiograph"),
        atom("RequiresEquipment", "NeuroImaging", "MRIScanner"),
        atom("RequiresEquipment", "NeuroImaging", "PortableMRI"),
        atom("RequiresEquipment", "PulmonaryFunctionTest", "Spirometer"),
        atom("LocatedIn", "Echocardiograph", "Cardiology"),
        atom("Operational", "Echocardiograph"),
        atom("LocatedIn", "MRIScanner", "Radiology"),
        atom("Operational", "MRIScanner"),
        atom("LocatedIn", "PortableMRI", "Neurology"),
        atom("Offline", "PortableMRI"),
        atom("LocatedIn", "Spirometer", "Pulmonology"),
        atom("Offline", "Spirometer"),
        # Specialist directory and qualifications.
        atom("BelongsTo", "Dr_Aris_Thorne", "Cardiology"),
        atom("QualifiedFor", "Dr_Aris_Thorne", "Echocardiography"),
        atom("BelongsTo", "Dr_Elena_Rostova", "Radiology"),
        atom("QualifiedFor", "Dr_Elena_Rostova", "NeuroImaging"),
        atom("BelongsTo", "Dr_Marcus_Vance", "Pulmonology"),
        atom("QualifiedFor", "Dr_Marcus_Vance", "PulmonaryFunctionTest"),
        # Appointment availability.
        atom("AvailableAt", "Dr_Aris_Thorne", "Mon_0900"),
        atom("AvailableAt", "Dr_Aris_Thorne", "Wed_1400"),
        atom("AvailableAt", "Dr_Elena_Rostova", "Tue_1030"),
        atom("AvailableAt", "Dr_Marcus_Vance", "Thu_1100"),
    ]
    for fact in facts:
        kb.add_fact(fact)

    # Direct qualification.
    kb.add_rule(
        atom("SpecialistCovers", "?S", "?Srv"),
        atom("QualifiedFor", "?S", "?Srv"),
    )
    # A parent qualification also covers a declared sub-specialty.
    kb.add_rule(
        atom("SpecialistCovers", "?S", "?SubSrv"),
        atom("SubSpecialtyOf", "?SubSrv", "?ParentSrv"),
        atom("QualifiedFor", "?S", "?ParentSrv"),
    )
    # A location is ready when it offers the service and has one required,
    # operational item of equipment on site.
    kb.add_rule(
        atom("DepartmentReady", "?D", "?Srv"),
        atom("OffersService", "?D", "?Srv"),
        atom("RequiresEquipment", "?Srv", "?E"),
        atom("LocatedIn", "?E", "?D"),
        atom("Operational", "?E"),
    )
    # Complete referral path: ready department, affiliated qualified specialist,
    # and an appointment slot.
    kb.add_rule(
        atom("RouteReferral", "?Srv", "?D", "?S", "?T"),
        atom("DepartmentReady", "?D", "?Srv"),
        atom("BelongsTo", "?S", "?D"),
        atom("SpecialistCovers", "?S", "?Srv"),
        atom("AvailableAt", "?S", "?T"),
    )
    # Explicit Offline facts make bottleneck detection positive and auditable.
    kb.add_rule(
        atom("EquipmentUnavailable", "?D", "?Srv", "?E"),
        atom("OffersService", "?D", "?Srv"),
        atom("RequiresEquipment", "?Srv", "?E"),
        atom("LocatedIn", "?E", "?D"),
        atom("Offline", "?E"),
    )
    # Available specialists by department and appointment time.
    kb.add_rule(
        atom("ActiveRoster", "?S", "?D", "?T"),
        atom("BelongsTo", "?S", "?D"),
        atom("AvailableAt", "?S", "?T"),
    )

    return kb
