import unittest
import json
from src.mcp_server import mcp
from src.engines import get_inference_engine

class TestMCPServer(unittest.IsolatedAsyncioTestCase):
    
    async def asyncSetUp(self):
        # Tools are tested on the singleton mcp instance
        pass
        
    async def test_list_tools(self):
        """Verify that the MCP server advertises exactly 4 tools with correct schemas."""
        tools = await mcp.list_tools()
        self.assertEqual(len(tools), 4)
        
        tool_names = [t.name for t in tools]
        self.assertIn("get_tennis_edge", tool_names)
        self.assertIn("get_calibration", tool_names)
        self.assertIn("get_player_stats", tool_names)
        self.assertIn("place_stink_bids", tool_names)

    async def test_get_player_stats_tool(self):
        """Verify that get_player_stats returns mid-tournament form and H2H records."""
        args = {
            'player_name': 'Roger Federer',
            'opponent_name': 'Rafael Nadal'
        }
        call_result = await mcp.call_tool("get_player_stats", args)
        content_list = call_result[0]
        
        self.assertEqual(len(content_list), 1)
        self.assertEqual(content_list[0].type, 'text')
        
        res = json.loads(content_list[0].text)
        self.assertEqual(res['player'], 'Roger Federer')
        self.assertIn('form_stats', res)
        self.assertIn('head_to_head', res)
        self.assertEqual(res['head_to_head']['player_a'], 'Roger Federer')
        self.assertEqual(res['head_to_head']['player_b'], 'Rafael Nadal')

    async def test_get_tennis_edge_tool(self):
        """Verify that get_tennis_edge calculates correct edge percentages and trade recommendations."""
        # Isolate test from real trained models and player states in the workspace
        inference_engine = get_inference_engine()
        old_model = inference_engine.model
        old_states = inference_engine.player_states
        
        try:
            inference_engine.model = None
            inference_engine.player_states = {}
            
            args = {
                'player_a': 'Roger Federer',
                'player_b': 'Rafael Nadal',
                'market_yes_price_cents': 40, # 40% implied
                'surface': 'hard'
            }
            call_result = await mcp.call_tool("get_tennis_edge", args)
            content_list = call_result[0]
            
            self.assertEqual(len(content_list), 1)
            self.assertEqual(content_list[0].type, 'text')
            
            res = json.loads(content_list[0].text)
            self.assertIn('calculated_edge', res)
            self.assertIn('trade_recommendation', res)
            self.assertIn('model_probabilities', res)
            
            # Roger Federer is 1500, Nadal 1500 (since no trained models yet in test environment) -> P(Federer) = 50%
            # YES is priced at 40c (implied 40%) -> edge should be 50% - 40% = +10% on YES
            self.assertEqual(res['calculated_edge'], "10.00%")
            self.assertEqual(res['trade_recommendation']['side'], "YES")
            self.assertEqual(res['trade_recommendation']['contract_on'], "Roger Federer")
        finally:
            inference_engine.model = old_model
            inference_engine.player_states = old_states

    async def test_get_tennis_edge_schema_exposes_minimum_edge(self):
        """Verify the auto-generated tool schema carries the minimum_edge parameter with its default."""
        tools = await mcp.list_tools()
        tool = next(t for t in tools if t.name == "get_tennis_edge")
        self.assertIn("minimum_edge", tool.inputSchema["properties"])
        self.assertEqual(tool.inputSchema["properties"]["minimum_edge"]["default"], 2.0)

    async def test_get_tennis_edge_minimum_edge_override(self):
        """Verify a caller-supplied minimum_edge reaches the controller and alters the decision."""
        inference_engine = get_inference_engine()
        old_model = inference_engine.model
        old_states = inference_engine.player_states
        
        try:
            inference_engine.model = None
            inference_engine.player_states = {}
            
            args = {
                'player_a': 'Player A',
                'player_b': 'Player B',
                'market_yes_price_cents': 40, # 40% implied, gross edge 10% -> net edge 8%
                'minimum_edge': 10.0
            }
            call_result = await mcp.call_tool("get_tennis_edge", args)
            res = json.loads(call_result[0][0].text)
            
            self.assertEqual(res['trade_recommendation']['decision'], "NO_TRADE")
            self.assertEqual(res['derivation']['minimum_edge'], "10.00%")
        finally:
            inference_engine.model = old_model
            inference_engine.player_states = old_states
        
    async def test_get_calibration_tool(self):
        """Verify that get_calibration returns calibration buckets and favorite-longshot bias text."""
        args = {
            'min_price_cents': 10,
            'max_price_cents': 90
        }
        call_result = await mcp.call_tool("get_calibration", args)
        content_list = call_result[0]
        
        self.assertEqual(len(content_list), 1)
        self.assertEqual(content_list[0].type, 'text')
        
        res = json.loads(content_list[0].text)
        self.assertIn('bias_analysis', res)
        self.assertIn('raw_buckets', res)
        self.assertTrue(len(res['raw_buckets']) > 0)
        
    async def test_place_stink_bids_tool(self):
        """Verify place_stink_bids triggers safe simulated limit orders."""
        args = {
            'ticker': 'TENNIS-26MAY-FEDERER-YES',
            'price_cents': 5,
            'quantity': 50,
            'side': 'no'
        }
        call_result = await mcp.call_tool("place_stink_bids", args)
        content_list = call_result[0]
        
        self.assertEqual(len(content_list), 1)
        self.assertEqual(content_list[0].type, 'text')
        
        res = json.loads(content_list[0].text)
        self.assertEqual(res['status'], 'submitted')
        self.assertEqual(res['price_cents'], 5)
        self.assertEqual(res['quantity'], 50)
        self.assertEqual(res['side'], 'no')
        self.assertTrue(res['dry_run'])

    async def test_carlos_alcaraz_stats(self):
        """Verify that get_player_stats returns the correct ELO-extracted age and hand for Carlos Alcaraz."""
        args = {
            'player_name': 'Carlos Alcaraz'
        }
        call_result = await mcp.call_tool("get_player_stats", args)
        content_list = call_result[0]
        
        self.assertEqual(len(content_list), 1)
        self.assertEqual(content_list[0].type, 'text')
        
        res = json.loads(content_list[0].text)
        self.assertEqual(res['player'], 'Carlos Alcaraz')
        
        profile = res['player_profile']
        self.assertTrue(profile['exists_in_dataset'])
        self.assertAlmostEqual(profile['age'], 22.9, delta=0.5)
        self.assertEqual(profile['hand'], 'R')
        
        form = res['form_stats']
        self.assertAlmostEqual(form['age'], 22.9, delta=0.5)
        self.assertEqual(form['hand'], 'R')

if __name__ == '__main__':
    unittest.main()
