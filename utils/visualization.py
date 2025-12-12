"""
Visualization utilities for the Travel Recommend application.
Provides map and chart generation functions.
"""
import plotly.graph_objects as go
import plotly.express as px


def create_attraction_map(attractions, center_lat, center_lon, title="Attractions Map", zoom=12):
    """
    Create an interactive map of attractions using Plotly.
    
    Args:
        attractions: List of attraction dicts with latitude, longitude, name, type
        center_lat: Center latitude for the map
        center_lon: Center longitude for the map
        title: Map title
        zoom: Initial zoom level
    
    Returns:
        Plotly figure object
    """
    # Filter attractions with valid coordinates (required for map plotting)
    valid_attractions = [
        a for a in attractions 
        if a.get('latitude') is not None and a.get('longitude') is not None
    ]
    
    if not valid_attractions:
        # Return empty map when no valid attractions are provided
        fig = go.Figure(go.Scattermapbox())
        fig.update_layout(
            mapbox_style="open-street-map",
            mapbox=dict(
                center=dict(lat=center_lat, lon=center_lon),
                zoom=zoom
            ),
            title=title,
            height=600
        )
        return fig
    
    # Extract data for plotting
    lats = [a['latitude'] for a in valid_attractions]
    lons = [a['longitude'] for a in valid_attractions]
    names = [a.get('name', 'Unknown') for a in valid_attractions]
    types = [a.get('type', 'Attraction') for a in valid_attractions]
    
    # Create hover text
    hover_texts = []
    for a in valid_attractions:
        text = f"<b>{a.get('name', 'Unknown')}</b><br>"
        text += f"Type: {a.get('type', 'Attraction')}<br>"
        if a.get('city'):
            text += f"City: {a['city']}<br>"
        if a.get('address_street'):
            text += f"Address: {a.get('address_number', '')} {a['address_street']}<br>"
        if a.get('opening_hours'):
            text += f"Hours: {a['opening_hours']}<br>"
        hover_texts.append(text)
    
    # Create interactive map with Plotly
    fig = go.Figure(go.Scattermapbox(
        lat=lats,
        lon=lons,
        mode='markers',
        marker=dict(
            size=12,
            color='red',
            opacity=0.7
        ),
        text=names,
        hovertext=hover_texts,
        hoverinfo='text'
    ))
    
    fig.update_layout(
        mapbox_style="open-street-map",
        mapbox=dict(
            center=dict(lat=center_lat, lon=center_lon),
            zoom=zoom
        ),
        title=title,
        height=600,
        margin=dict(l=0, r=0, t=40, b=0)
    )
    
    return fig


def create_bar_chart(data, x_col, y_col, title="Bar Chart", color=None):
    """
    Create a bar chart using Plotly Express.
    
    Args:
        data: DataFrame or list of dicts
        x_col: Column name for x-axis
        y_col: Column name for y-axis
        title: Chart title
        color: Column name for color grouping (optional)
    
    Returns:
        Plotly figure object for interactive bar chart
    """
    fig = px.bar(
        data,
        x=x_col,
        y=y_col,
        title=title,
        color=color
    )
    
    fig.update_layout(
        height=400,
        margin=dict(l=0, r=0, t=40, b=0)
    )
    
    return fig


def create_pie_chart(data, names_col, values_col, title="Pie Chart"):
    """
    Create a pie chart using Plotly Express.
    
    Args:
        data: DataFrame or list of dicts
        names_col: Column name for slice names
        values_col: Column name for slice values
        title: Chart title
    
    Returns:
        Plotly figure object
    """
    fig = px.pie(
        data,
        names=names_col,
        values=values_col,
        title=title
    )
    
    fig.update_layout(
        height=400,
        margin=dict(l=0, r=0, t=40, b=0)
    )
    
    return fig
