import logging
import time
import unittest
from datetime import datetime
from typing import get_args

import pds.peppi as pep  # type: ignore
from pds.api_client import PdsProduct

# logger = logging.getLogger(__name__)


class ProductsTestCase(unittest.TestCase):
    MAX_ITERATIONS = 1000
    """Maximum number of iterations over query results to perform before ending test."""

    def setUp(self) -> None:
        self.client = pep.PDSRegistryClient()
        self.products = pep.Products(self.client)

    def test_all(self):
        n = 0
        for p in self.products:
            n += 1
            assert isinstance(p, PdsProduct)
            if n > self.MAX_ITERATIONS:
                break

        assert True

    def test_fields(self):
        selected_fields = ["pds:Primary_Result_Summary.pds:processing_level", "pds:File.pds:file_name"]
        non_selected_fields_examples = ["pds:Time_Coordinates.pds:stop_date_time", "pds:Identification_Area.pds:title"]
        for p in self.products.fields(selected_fields):
            break

        for field in selected_fields:
            assert field in p.properties

        for field in non_selected_fields_examples:
            assert field not in p.properties

    def test_as_dataframe_with_missing_columns(self):
        start_date = datetime.fromisoformat("1970-03-25T00:00:00")
        end_date = datetime.fromisoformat("1970-04-01T23:59:59")
        apollo12_data = (
            self.products.has_instrument("urn:nasa:pds:context:instrument:pse.a12a")
            .after(start_date)
            .before(end_date)
            .observationals()
        )

        # Convert to a pandas DataFrame to examine the results
        df = apollo12_data.as_dataframe(max_rows=10)
        assert len(df) == 10

    def test_as_dataframe(self):
        selected_fields = ["pds:Time_Coordinates.pds:start_date_time", "pds:Time_Coordinates.pds:stop_date_time"]
        df = (
            self.products.of_collection("urn:nasa:pds:apollo_pse:data_seed::1.0")
            .fields(selected_fields)
            .as_dataframe(max_rows=10)
        )

        assert len(df) == 10

        for field in selected_fields:
            assert field in df.columns

        assert isinstance(df["pds:Time_Coordinates.pds:start_date_time"].iloc[0], str)

    def test_empty_dataframe(self):
        df = self.products.of_collection("non_existing_collection").as_dataframe()
        assert df is None

    def test_count(self):

        # do a random query first
        lidvid = "urn:nasa:pds:apollo_pse:data_seed::1.0"
        my_products = self.products.of_collection(lidvid)

        # get first product first as a reference to make sure count does not have side effect on the query results
        for p in my_products:
            first_product_lidvid = p.id
            break

        # do the regular scenario of getting the count of products
        # with the previously done query
        my_products = self.products.of_collection(lidvid)
        first_count = my_products.count()

        assert first_count == 42742

        for p in my_products:
            # check that pagination was properly reset
            assert first_product_lidvid == p.id
            break

        # check that the count still matches after doing some pagination
        assert my_products.count() == first_count

    def test_count_returns_integer(self):
        """Regression test for #168: count() returned None because reset() was called before the return value was captured."""
        count = self.products.count()
        assert count is not None
        assert isinstance(count, int)
        assert count > 0

    def test_query_modification_during_pagination(self):
        for i, p in enumerate(self.products):
            i += 1
            assert isinstance(p, PdsProduct)

            if i > self.MAX_ITERATIONS:
                # Attempt to modify the query clause while there are still results
                # to paginate through. This should result in a RuntimeError.
                with self.assertRaises(RuntimeError):
                    self.products.observationals()

                # Now reset the state on the Products instance. This should
                # allow clauses to be added again
                self.products.reset()

                try:
                    self.products.observationals()
                except RuntimeError:
                    self.fail("Unexpected RuntimeError raised")

                break

    def test_has_target(self):
        lid = "urn:nasa:pds:context:target:asteroid.65803_didymos"
        n = 0
        for p in self.products.has_target(lid):
            n += 1
            assert lid in p.properties["ref_lid_target"]
            if n > self.MAX_ITERATIONS:
                break

        assert n > 0

    def test_products_with_target(self):
        test_cases = [
            {"title": "mars", "expected_lid": "urn:nasa:pds:context:target:planet.mars"},
            {"title": "moon", "expected_lid": "urn:nasa:pds:context:target:satellite.earth.moon"},
            {"title": "saturn", "expected_lid": "urn:nasa:pds:context:target:planet.saturn"},
        ]

        for test_case in test_cases:
            title = test_case["title"]
            n = 0
            self.products = self.products.has_target(title)

            expected_lid = test_case["expected_lid"]
            assert str(self.products) == f'((ref_lid_target eq "{expected_lid}"))'

            for p in self.products:
                n += 1
                assert expected_lid in p.properties["ref_lid_target"]
                if n > self.MAX_ITERATIONS:
                    break

            # Make sure we got at least one result back
            assert n > 0

            # Reset query builder for next iteration
            self.products.reset()

    def test_product_has_target_not_found_raise_warning(self):
        with self.assertLogs(level="INFO") as log:
            self.products = self.products.has_target("not_existing_target_title")
            for _ in self.products:
                break

            self.assertTrue(any(item.startswith("WARNING") for item in log.output))

    def test_has_investigation(self):
        lid = "urn:nasa:pds:context:investigation:individual_investigation.lab.hydrocarbon_spectra"
        n = 0
        for p in self.products.has_investigation(lid):
            n += 1
            assert lid in p.properties["ref_lid_investigation"]
            if n > self.MAX_ITERATIONS:
                break

    def test_before(self):
        iso8601_date = "2005-07-06T05:50:23Z".replace("Z", "+00:00")
        date_ref = datetime.fromisoformat(iso8601_date)
        n = 0
        for p in self.products.before(date_ref):
            n += 1
            iso8601_date_found = p.start_date_time.replace("Z", "+00:00")
            date_found = datetime.fromisoformat(iso8601_date_found)
            assert date_found <= date_ref
            if n > self.MAX_ITERATIONS:
                break

    def test_after(self):
        iso8601_date = "2005-07-07T05:50:23Z".replace("Z", "+00:00")
        date_ref = datetime.fromisoformat(iso8601_date)
        n = 0
        for p in self.products.after(date_ref):
            n += 1
            iso8601_date_found = p.start_date_time.replace("Z", "+00:00")
            date_found = datetime.fromisoformat(iso8601_date_found)
            assert date_found >= date_ref
            if n > self.MAX_ITERATIONS:
                break

    def test_before_and_has_target(self):
        lidvid = "urn:nasa:pds:context:target:comet.9p_tempel_1"
        iso8601_date = "2005-07-06T05:47:25+00:00"
        date_ref = datetime.fromisoformat(iso8601_date)
        n = 0
        for p in self.products.has_target(lidvid).before(date_ref):
            n += 1
            assert lidvid in p.properties["ref_lid_target"]
            iso8601_date_found = p.start_date_time.replace("Z", "+00:00")
            date_found = datetime.fromisoformat(iso8601_date_found)
            assert date_found <= date_ref
            if n > self.MAX_ITERATIONS:
                break

    def test_products_of_collection(self):
        lidvid = "urn:nasa:pds:apollo_pse:data_seed::1.0"
        n = 0
        for p in self.products.of_collection(lidvid):
            n += 1
            found_id = p.properties["ops:Provenance.ops:parent_collection_identifier"][0]
            assert found_id == lidvid
            if n > self.MAX_ITERATIONS:
                break

    def test_observationals(self):
        n = 0
        for p in self.products.observationals():
            n += 1
            assert "Product_Observational" in p.properties["product_class"]
            if n > self.MAX_ITERATIONS:
                break

    def test_collections(self):
        n = 0
        for p in self.products.collections():
            n += 1
            assert "Product_Collection" in p.properties["product_class"]
            if n > self.MAX_ITERATIONS:
                break

    def test_collections_with_type(self):
        collection_types = ["Context", "Data", "Browse"]
        for collection_type in collection_types:
            n = 0
            for p in self.products.collections(collection_type=collection_type):
                n += 1
                assert "Product_Collection" in p.properties["product_class"]
                assert collection_type in p.properties["pds:Collection.pds:collection_type"]
                if n > self.MAX_ITERATIONS:
                    self.products.reset()
                    break

    def test_bundles(self):
        n = 0
        for p in self.products.bundles():
            n += 1
            assert "Product_Bundle" in p.properties["product_class"]
            if n > self.MAX_ITERATIONS:
                break

    def test_has_instrument(self):
        lidvid = "urn:nasa:pds:context:instrument:cls.farir_beamline"
        n = 0
        for p in self.products.has_instrument(lidvid):
            n += 1
            assert lidvid in p.properties["ref_lid_instrument"]
            if n > self.MAX_ITERATIONS:
                break

    def test_has_instrument_host(self):
        lidvid = "urn:nasa:pds:context:instrument_host:spacecraft.insight"
        n = 0
        for p in self.products.has_instrument_host(lidvid):
            n += 1
            assert lidvid in p.properties["ref_lid_instrument_host"]
            if n > self.MAX_ITERATIONS:
                break

    def test_has_processing_level(self):
        for processing_level in get_args(pep.query_builder.PROCESSING_LEVELS):
            n = 0
            for p in self.products.has_processing_level(processing_level):
                n += 1
                expected_level = processing_level.replace("-", " ").title()
                assert expected_level in p.properties["pds:Primary_Result_Summary.pds:processing_level"]
                if n > self.MAX_ITERATIONS:
                    self.products.reset()
                    break

    def test_has_processing_level_matches_pds4_values(self):
        pds4_values = {
            "telemetry": "Telemetry",
            "raw": "Raw",
            "partially-processed": "Partially Processed",
            "calibrated": "Calibrated",
            "derived": "Derived",
        }
        assert set(pds4_values) == set(get_args(pep.query_builder.PROCESSING_LEVELS))

        for processing_level, pds4_value in pds4_values.items():
            products = pep.Products(self.client).has_processing_level(processing_level)
            assert str(products) == f'(pds:Primary_Result_Summary.pds:processing_level eq "{pds4_value}")'

    def test_with_doi(self):
        doi = "10.17189/1522910"
        n = 0
        for p in self.products.with_doi(doi):
            n += 1
            assert doi in p.properties["pds:Citation_Information.pds:doi"]
            if n > self.MAX_ITERATIONS:
                break
        assert n > 0

    def test_with_doi_url(self):
        doi_identifier = "10.17189/1522910"
        doi_url = f"https://doi.org/{doi_identifier}"
        n = 0
        for p in self.products.with_doi(doi_url):
            n += 1
            # Verify that the identifier (not the full URL) is in the properties
            assert doi_identifier in p.properties["pds:Citation_Information.pds:doi"]
            if n > self.MAX_ITERATIONS:
                break
        assert n > 0

    def test_get(self):
        lid = "urn:nasa:pds:lab.hydrocarbon_spectra:document:n2h2202k295k"
        vid = "1.0"
        lidvid = f"{lid}::{vid}"
        n = 0
        for p in self.products.get(lidvid):
            n += 1
            assert lid in p.properties["lid"]
            assert vid in p.properties["vid"]
            if n > self.MAX_ITERATIONS:
                break

    def test_get_builds_lid_query(self):
        lid = "urn:nasa:pds:context:target:planet.mars"
        assert str(self.products.get(lid)) == f'(lid eq "{lid}")'

    def test_get_builds_lidvid_query(self):
        lidvid = "urn:nasa:pds:context:target:planet.mars::1.0"
        assert str(self.products.get(lidvid)) == f'(lidvid eq "{lidvid}")'

    def test_get_builds_doi_query(self):
        doi = "10.17189/1522910"
        assert str(self.products.get(doi)) == f'(pds:Citation_Information.pds:doi eq "{doi}")'

    def test_get_raises_for_invalid_doi(self):
        with self.assertRaises(ValueError):
            self.products.get("10.12/not-a-valid-doi")

    def test_get_raises_for_unknown_identifier(self):
        with self.assertRaises(ValueError):
            self.products.get("not-a-valid-identifier")

    def test_filter(self):
        node_name = "PDS_ATM"
        clause = f'ops:Harvest_Info.ops:node_name eq "{node_name}"'
        n = 0
        for p in self.products.filter(clause):
            n += 1
            assert node_name in p.properties["ops:Harvest_Info.ops:node_name"]
            if n > self.MAX_ITERATIONS:
                break

    def test_has_target_mercury_observationals(self):
        for i, p in enumerate(self.products.has_target("mercury").observationals()):
            assert p.properties["ref_lid_target"][0] == "urn:nasa:pds:context:target:planet.mercury"
            assert p.properties["product_class"][0] == "Product_Observational"
            if i > self.MAX_ITERATIONS:
                break

        assert i == self.MAX_ITERATIONS + 1

def test_performance():
    # test created from an example which failed to revolved at some point
    # see ticket https://github.com/NASA-PDS/peppi/issues/104

    # Create a client connection to the PDS Registry
    client = pep.PDSRegistryClient()

    # Define context identifiers
    pluto_target_id = "urn:nasa:pds:context:target:dwarf_planet.134340_pluto"
    new_horizons_mission_id = "urn:nasa:pds:context:investigation:mission.new_horizons"

    # Query for Pluto data from New Horizons
    pluto_products = pep.Products(client).has_investigation(new_horizons_mission_id) \
        .has_target(pluto_target_id) \
        .observationals()
    print(pluto_products)

    # Display products
    start_time = time.perf_counter()
    for i, p in enumerate(pluto_products):
        if i >= 1: break  # Just show first 5
        print(f"{p.id}: {p.properties.get('ops:Label.ops:title', 'No title')}")

    # Record the end time
    end_time = time.perf_counter()

    # Calculate and print the duration
    duration = end_time - start_time
    assert duration < 5


if __name__ == "__main__":
    unittest.main()
