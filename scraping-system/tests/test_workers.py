import pytest
from workers.tasks import run_client_scraping, cleanup_old_data

class TestWorkers:
    
    @pytest.mark.asyncio
    async def test_scraping_task(self):
        # Mock test
        result = run_client_scraping.apply(args=['cliente_test'])
        assert result.status == 'SUCCESS'
    
    def test_cleanup_task(self):
        result = cleanup_old_data.apply()
        assert 'deleted_products' in result.result