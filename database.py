import json
import os

class DataEngine:
    def __init__(self, filename="app_data.json"):
        self.filename = filename
        # Predefined constants based on specifications [cite: 13, 14, 15]
        self.UNITS = ["-", "kg", "g", "L", "mL", "can", "package"]
        self.SECTIONS = [
            "Bakery", "Fruits&Vegetables", "Meat", "Fridge", 
            "Cheese&Salami", "Milk products", "Can&Dry food", 
            "Drinks", "Detergents&Household"
        ]
        self.SHOPS = ["Lidl", "Kaufland", "Rewe", "Dm"]
        
        # Core data structures [cite: 16]
        self.storage_ingredients = {}  # { name: {unit, section, shop} } [cite: 16]
        self.meals = {}                # { meal_name: [ {name, quantity}, ... ] } [cite: 16]
        self.weekly_plan = []          # [ meal_name1, meal_name2, ... ] [cite: 16]
        
        self.load_data()

    def load_data(self):
        """Loads data from JSON file if it exists."""
        if os.path.exists(self.filename):
            try:
                with open(self.filename, "r") as f:  # Fixed the read mode typo here
                    data = json.load(f)
                    self.storage_ingredients = data.get("storage_ingredients", {})
                    self.meals = data.get("meals", {})
                    self.weekly_plan = data.get("weekly_plan", [])
            except Exception as e:
                print(f"Error loading data: {e}. Starting with clean data.")

    def save_data(self):
        """Saves current state to JSON file."""
        data = {
            "storage_ingredients": self.storage_ingredients,
            "meals": self.meals,
            "weekly_plan": self.weekly_plan
        }
        with open(self.filename, "w") as f:
            json.dump(data, f, indent=4)

    def format_quantity(self, quantity):
        """Formats quantity to 1 decimal place if float, or whole number if integer."""
        try:
            val = float(quantity)
            if val == int(val):
                return int(val)
            return round(val, 1)
        except (ValueError, TypeError):
            return 0

    def add_global_ingredient(self, name, unit="-", section="Fridge", shop="Lidl"):
        """Creates an ingredient in global storage if it doesn't exist. Keeps it locked if it does."""
        clean_name = name.strip().lower().title() # Case-insensitive protection
        
        # Rule: Make sure the ingredient with the same name doesn't get created twice [cite: 16]
        if clean_name not in self.storage_ingredients:
            self.storage_ingredients[clean_name] = {
                "unit": unit if unit in self.UNITS else "-",
                "section": section if section in self.SECTIONS else "Fridge",
                "shop": shop if shop in self.SHOPS else "Lidl"
            }
            self.save_data()
            return clean_name, True # Newly created
            
        # Rule: Once created, name, unit, section, and shop remain LOCKED 
        # We return False to indicate it already existed, without changing any properties.
        return clean_name, False 

    def generate_shopping_list(self):
        """Aggregates, sums, and sorts ingredients from the weekly plan."""
        aggregated = {}

        # 1. Aggregate and sum quantities from all selected meals [cite: 24]
        for meal_name in self.weekly_plan:
            if meal_name in self.meals:
                for item in self.meals[meal_name]:
                    name = item["name"]
                    qty = self.format_quantity(item["quantity"])
                    
                    if name in self.storage_ingredients:
                        if name not in aggregated:
                            aggregated[name] = qty
                        else:
                            aggregated[name] += qty

        # 2. Structure data by Shop -> Section -> Ingredient [cite: 23, 25]
        structured_list = {}
        
        # Ensure correct shop ordering priority: Lidl, Kaufland, Rewe, Dm [cite: 28, 29]
        for shop in self.SHOPS:
            shop_items = {}
            
            # Ensure correct section ordering priority [cite: 26, 27]
            for section in self.SECTIONS:
                items_in_section = []
                for name, total_qty in aggregated.items():
                    meta = self.storage_ingredients[name]
                    if meta["shop"] == shop and meta["section"] == section:
                        items_in_section.append({
                            "name": name,
                            "quantity": self.format_quantity(total_qty),
                            "unit": meta["unit"],
                            "checked": False
                        })
                
                if items_in_section:
                    shop_items[section] = items_in_section
            
            # Rule: Only display the shop if there is actually something to buy there
            if shop_items:
                structured_list[shop] = shop_items
                
        return structured_list

    def generate_iphone_notes_format(self, structured_list):
        """Formats the structured list into iPhone Notes interactive checkboxes format."""
        notes_text = ""
        for shop in self.SHOPS:
            if shop in structured_list:
                notes_text += f"\n============ {shop} ============\n"
                for section in self.SECTIONS:
                    if section in structured_list[shop]:
                        notes_text += f"\n--- {section} ---\n"
                        for item in structured_list[shop][section]:
                            qty_str = f" {item['quantity']}" if item['quantity'] > 0 else ""
                            unit_str = f" {item['unit']}" if item['unit'] != "-" else ""
                            # Format utilizing [ ] which iOS Notes converts to native checkboxes
                            notes_text += f"[ ] {item['name']}{qty_str}{unit_str}\n"
        return notes_text.strip()